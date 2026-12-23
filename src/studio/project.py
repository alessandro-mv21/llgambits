"""An open project: its files on disk, what loads from them and what is wrong.

A project is a folder with a `project.json` file and a `content/` folder that
holds one JSON file per content, in the folder of its kind (`content/skills/
fireball.json`), as the engine reads them. The engine refuses a set of files
with any problem; a `Project` is tolerant: a file that does not load is a
problem and an entry of the library with no definition, and everything else
still loads. It notices changes made to the files on disk (`refresh`) and
reloads.
"""

import threading
from collections import Counter, defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError

from src.engine.catalog import KINDS, Catalog
from src.engine.content.errors import ContentError, ContentErrors
from src.engine.content.loading import (
    Document,
    build_catalog,
    check_documents,
    read_documents,
)
from src.engine.content.refs import (
    node_refs,
    referenced_content,
    walk_content,
    walk_scenario,
)
from src.engine.content.writing import format_json
from src.studio.assets import asset_files
from src.studio.errors import StudioError
from src.studio.presentation import (
    PRESENTATION_FILE,
    Colour,
    PresentationFile,
    load_presentation,
)

PROJECT_FILE = "project.json"
CONTENT_DIR = "content"
TRASH_DIR = ".trash"
"""Folder of the project, next to `content/`, that holds the deleted contents
(`.trash/<kind>/<id>--<time>.json`, and `.trash/replays/` for the replays).
The loader and the snapshot never look in it."""

REPLAYS_DIR = "replays"
"""Folder of the project, next to `content/`, that holds the saved replays
(`replays/<name>.json`). The loader and the snapshot never look in it."""

Kind = Literal[
    "elements",
    "resources",
    "statuses",
    "passives",
    "skills",
    "zones",
    "units",
    "scenarios",
]
"""A kind of content, as the API names it: the keys of `KINDS`, in its order.

The API models use it so that the OpenAPI description lists the kinds.
"""

_Key = tuple[str, str]
"""A content: its kind and its id."""

_Snapshot = frozenset[tuple[str, int, int, int]]
"""The files of a project: relative path, modification time in ns, size and inode."""


class TeamColours(BaseModel):
    """The colours of the two teams on the board.

    Both are required wherever the colours are given; a project without the
    key gets `default_team_colours`.

    Attributes:
        player: Colour of the player's units.
        opponent: Colour of the opponent's units.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    player: Colour
    opponent: Colour


def default_team_colours() -> TeamColours:
    """Gives the colours of a new project, or of a `project.json` without any.

    Each reaches a contrast of 3:1 against the paper of the light theme and of
    the dark one (WCAG 1.4.11 for graphics), so a token ringed in its team
    colour reads on both.
    """
    return TeamColours(player="#2f7fd0", opponent="#d4552f")


class ProjectFile(BaseModel):
    """The contents of a project's `project.json`.

    Like the content files, it is strict: a key it does not define is refused,
    and so is a value of another type (a `seed` written as a string).

    Attributes:
        format: Version of the file format; always 1.
        name: Display name of the project, 1 to 80 characters.
        seed: Seed of the random numbers of the project's simulations.
        team_colours: Colours of the two teams on the board.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    format: Literal[1]
    name: str = Field(min_length=1, max_length=80)
    seed: StrictInt = 1
    team_colours: TeamColours = Field(default_factory=default_team_colours)

    @classmethod
    def read(cls, folder: Path) -> ProjectFile:
        """Reads and validates the `project.json` of `folder`.

        Args:
            folder: Absolute path of an existing folder.

        Returns:
            The parsed file.

        Raises:
            StudioError: If the folder has no `project.json` (status 400), or
                the file cannot be read or is not valid; the message names the
                first invalid field.
        """
        file = folder / PROJECT_FILE
        if not file.is_file():
            raise StudioError(
                f"{folder} is not a project: it has no {PROJECT_FILE}",
                path=str(folder),
            )
        try:
            return cls.model_validate_json(file.read_bytes())
        except ValidationError as error:
            first = error.errors()[0]
            where = ".".join(str(part) for part in first["loc"])
            reason = f"{where}: {first['msg']}" if where else first["msg"]
            raise StudioError(
                f"{PROJECT_FILE} is not valid: {reason}", path=str(file)
            ) from error
        except OSError as error:
            raise StudioError(
                f"{PROJECT_FILE} cannot be read: {error.strerror or error}",
                path=str(file),
            ) from error

    def text(self) -> str:
        """Gives the text of the file: every field, in the layout of the files.

        That layout is two-space indentation, an object on one line when it
        fits in 88 columns, and a final newline (see `format_json`).
        """
        return format_json(self.model_dump(mode="json"))

    def write(self, folder: Path) -> None:
        """Writes this file as the `project.json` of `folder`."""
        (folder / PROJECT_FILE).write_text(self.text(), encoding="utf-8")


@dataclass(frozen=True)
class Problem:
    """Something wrong in a file of the project.

    Attributes:
        path: The file, relative to the project folder with `/` separators
            (`content/skills/fireball.json`).
        kind: Kind of content the file is for, from its folder; None for
            `project.json` and files outside the folders of the kinds.
        id: Id of the content, the name of the file without `.json`; None when
            `kind` is.
        field: Path of the field inside the file, such as
            `effects[0].effect.power`; empty when the problem is about the
            file as a whole.
        message: What is wrong, in a sentence.
    """

    path: str
    kind: Kind | None
    id: str | None
    field: str
    message: str

    def __str__(self) -> str:
        """Formats the problem as `path: field: message`, without `field` if empty."""
        if self.field:
            return f"{self.path}: {self.field}: {self.message}"
        return f"{self.path}: {self.message}"


@dataclass(frozen=True)
class Entry:
    """A content file of the project, whether or not it loads.

    Attributes:
        kind: Kind of content, from the folder of the file.
        id: Id of the content, the name of the file without `.json`.
        path: The file, relative to the project folder with `/` separators.
        name: The `name` the file gives, None if the file is not valid JSON or
            has no `name` that is a string.
        problems: How many problems the file has.
        playable: For a scenario, whether it can be played: its file loads and
            so does everything it refers to. None for the other kinds.
        unplayable_reason: For a scenario that is not playable, the first
            problem that stops it, as `path: field: message`; else None.
    """

    kind: Kind
    id: str
    path: str
    name: str | None
    problems: int
    playable: bool | None
    unplayable_reason: str | None


@dataclass(frozen=True)
class ProjectState:
    """Everything a load of the project produced, replaced as a whole.

    A reader takes the state once (`Project.state`) and sees one consistent
    load, even while another thread refreshes the project. The lists and
    mappings belong to the state and must not be modified.

    Attributes:
        snapshot: The state of the files when the load began.
        revision: Starts at 1 and grows by one each time `Project.refresh`
            finds that the files changed. Clients compare it to know when to
            reload.
        file: The `project.json` as last read; if it becomes invalid, the last
            valid one is kept and the file is reported as a problem.
        presentation: What could be read of `presentation.json`: an empty
            presentation when there is no file, and only the entries that
            validate when it has problems.
        presentation_hash: Names the file's text as it was read (`content_hash`;
            that of an empty text when there is no file), for a save to say
            which version it started from.
        problems: Every problem of every file, `project.json` and
            `presentation.json` included, ordered by path then field; for one
            field, in the order the engine found them.
        entries: One entry per content file found under `content/<kind>/`,
            ordered by kind (the order of `KINDS`) and then id.
        catalog: What loads from the files, each content as the engine
            validated it.
        by_key: The entries by kind and id.
        uses: What each loaded content names (see `uses_of`).
        used_by: Who names each content (see `used_by_of`).
    """

    snapshot: _Snapshot
    revision: int
    file: ProjectFile
    presentation: PresentationFile
    presentation_hash: str
    problems: list[Problem]
    entries: list[Entry]
    catalog: Catalog
    by_key: dict[_Key, Entry]
    uses: dict[_Key, list[_Key]]
    used_by: dict[_Key, list[_Key]]

    def counts(self) -> dict[str, int]:
        """Counts the entries of each kind.

        Returns:
            The number of entries for every kind of `KINDS`, in its order;
            zero for a kind with none.
        """
        found = Counter(entry.kind for entry in self.entries)
        return {kind: found[kind] for kind in KINDS}

    def entry(self, kind: str, content_id: str) -> Entry | None:
        """Finds the entry of a content file.

        Args:
            kind: Kind of content.
            content_id: Id of the content.

        Returns:
            The entry, None if the project has no such file.
        """
        return self.by_key.get((kind, content_id))

    def problems_of(self, path: str) -> list[Problem]:
        """Lists the problems of one file.

        Args:
            path: The file, relative to the project folder.

        Returns:
            Its problems, ordered by field.
        """
        return [problem for problem in self.problems if problem.path == path]

    def uses_of(self, kind: str, content_id: str) -> list[_Key]:
        """Lists the contents that a content names.

        Only contents with a file in the project are listed (also those whose
        file does not load), whatever they are used for, and never the content
        itself. The rules that are part of the engine, such as the physical
        element, are not contents.

        Args:
            kind: Kind of the content.
            content_id: Its id.

        Returns:
            Their kinds and ids, by kind (the order of `KINDS`) and then id;
            empty if the content did not load (its file is a problem and its
            definition is not known).
        """
        return list(self.uses.get((kind, content_id), []))

    def used_by_of(self, kind: str, content_id: str) -> list[_Key]:
        """Lists the contents that name a content.

        Args:
            kind: Kind of the content.
            content_id: Its id.

        Returns:
            Their kinds and ids, ordered as in `uses_of`; also for a content
            that did not load, so that the effect of fixing it can be seen.
            Contents that did not load name nothing.
        """
        return list(self.used_by.get((kind, content_id), []))


class Project:
    """The project folder that is open, loaded and kept up to date.

    The loaded state is one `ProjectState` that `refresh` replaces as a whole,
    so a request that reads it while another thread refreshes sees either the
    old state or the new one, never a mix: it takes `state()` once and reads
    everything from it.

    Attributes:
        root: Absolute path of the project folder.
        write_lock: Held by whoever reads a content file in order to write it
            back, so that two saves do not both pass the check on the same
            version.
    """

    def __init__(self, root: Path, file: ProjectFile) -> None:
        """Opens a project and loads its contents.

        Args:
            root: Absolute path of the project folder.
            file: Its `project.json`, already read.
        """
        self.root = root
        self.write_lock = threading.Lock()
        self._lock = threading.Lock()
        self._state = self._load(self._take_snapshot(), 1, file)

    def state(self) -> ProjectState:
        """Gives the state of the last load."""
        return self._state

    def refresh(self) -> bool:
        """Reloads the project if its files changed since the last load.

        A change is `project.json`, `presentation.json`, a `*.json` file in
        the folder of a kind under `content/` (the files the loader reads) or
        an image of `assets/` that was added, deleted or modified (a different
        modification time, size or inode: an atomic save puts a new file in
        place, which has a new inode even when the size and the timestamp tick
        are the same). Other files do not count, and an unchanged project is
        not read again. If the load fails, nothing changes and the next call
        tries again.

        Returns:
            Whether the files changed; if so, `revision` grew by one.
        """
        with self._lock:
            current = self._state
            snapshot = self._take_snapshot()
            if snapshot == current.snapshot:
                return False
            self._state = self._load(snapshot, current.revision + 1, current.file)
            return True

    def _take_snapshot(self) -> _Snapshot:
        """Records the files the loader reads and their state.

        These are `project.json`, `presentation.json`, the `*.json` files of
        the folder of each kind under `content/`, found as `read_documents`
        finds them, and the images of `assets/` (see `asset_files`). A file that
        cannot be examined, because it vanished while the folders were being
        scanned, is left out: it counts as deleted.
        """
        files = [self.root / PROJECT_FILE, self.root / PRESENTATION_FILE]
        for kind in KINDS:
            folder = self.root / CONTENT_DIR / kind
            if folder.is_dir():
                files.extend(path for path in folder.glob("*.json") if path.is_file())
        files.extend(asset_files(self.root))
        snapshot = set()
        for path in files:
            try:
                info = path.stat()
            except OSError:
                continue
            relative = path.relative_to(self.root).as_posix()
            snapshot.add((relative, info.st_mtime_ns, info.st_size, info.st_ino))
        return frozenset(snapshot)

    def _load(
        self, snapshot: _Snapshot, revision: int, previous: ProjectFile
    ) -> ProjectState:
        """Reads the files and builds the state of a load.

        Args:
            snapshot: The state of the files, taken before reading them.
            revision: Revision of the new state.
            previous: The `project.json` kept if the file cannot be read now.
        """
        found: list[Problem] = []
        try:
            file = ProjectFile.read(self.root)
        except StudioError as error:
            file = previous
            found.append(Problem(PROJECT_FILE, None, None, "", error.message))
        presentation_hash, presentation, wrong = load_presentation(self.root)
        found.extend(
            Problem(PRESENTATION_FILE, None, None, field, message)
            for field, message in wrong
        )
        documents, read_errors = read_documents([self.root / CONTENT_DIR])
        catalog, check_errors = check_documents(documents)
        found.extend(self._problem(e) for e in (*read_errors, *check_errors))
        entries = self._entries(documents, read_errors, catalog, found)
        by_key = {(entry.kind, entry.id): entry for entry in entries}
        uses, used_by = self._references(catalog, by_key.keys())
        return ProjectState(
            snapshot,
            revision,
            file,
            presentation,
            presentation_hash,
            sorted(found, key=lambda p: (p.path, p.field)),
            entries,
            catalog,
            by_key,
            uses,
            used_by,
        )

    def _relative(self, path: str) -> str:
        """Gives the path of a file of the project relative to its folder."""
        return Path(path).relative_to(self.root).as_posix()

    def _problem(self, error: ContentError) -> Problem:
        """Converts an error of the engine, making its path relative."""
        relative = self._relative(error.path)
        kind = cast(Kind, PurePosixPath(relative).parent.name)
        return Problem(
            relative, kind, PurePosixPath(relative).stem, error.field, error.reason
        )

    def _entries(
        self,
        documents: list[Document],
        read_errors: list[ContentError],
        catalog: Catalog,
        found: list[Problem],
    ) -> list[Entry]:
        """Builds the entries, telling for each scenario whether it is playable.

        Args:
            documents: The files that hold valid JSON.
            read_errors: The files that could not be read or parsed.
            catalog: What loads from the documents.
            found: Every problem, in the order the engine reported them.
        """
        first: dict[str, Problem] = {}
        for problem in found:
            first.setdefault(problem.path, problem)
        counts = Counter(problem.path for problem in found)
        loaded = set(catalog.paths.values())
        by_path = {document.path: document for document in documents}
        files = [(d.kind, d.path, d.data) for d in documents]
        files += [(Path(e.path).parent.name, e.path, None) for e in read_errors]
        entries = []
        for kind, path, data in files:
            relative = self._relative(path)
            content_id = Path(path).stem
            name = data.get("name") if isinstance(data, dict) else None
            playable, reason = None, None
            if kind == "scenarios" and path not in loaded:
                playable, reason = False, str(first[relative])
            elif kind == "scenarios":
                reason = self._unplayable_reason(catalog, content_id, by_path)
                playable = reason is None
            entries.append(
                Entry(
                    cast(Kind, kind),
                    content_id,
                    relative,
                    name if isinstance(name, str) else None,
                    counts[relative],
                    playable,
                    reason,
                )
            )
        order = list(KINDS)
        return sorted(entries, key=lambda e: (order.index(e.kind), e.id))

    def _unplayable_reason(
        self, catalog: Catalog, scenario_id: str, by_path: dict[str, Document]
    ) -> str | None:
        """Tells what stops a scenario that loads from being played.

        The scenario and the contents it refers to are loaded on their own,
        as the engine would load a project made of them. A file that does not
        load is not in the catalog, so whoever refers to it fails there with an
        unknown id.

        Args:
            catalog: What loads from the project's files.
            scenario_id: Id of a scenario of the catalog.
            by_path: The documents, by the path they were read from.

        Returns:
            The first problem as `path: field: message`, None if the scenario
            is playable.
        """
        needed = referenced_content(catalog, scenario_id)
        documents = [
            by_path[catalog.paths[(kind, content_id)]]
            for kind in KINDS
            for content_id in needed[kind]
        ]
        try:
            build_catalog(documents)
        except ContentErrors as raised:
            return str(self._problem(raised.errors[0]))
        return None

    def _references(
        self, catalog: Catalog, files: Collection[_Key]
    ) -> tuple[dict[_Key, list[_Key]], dict[_Key, list[_Key]]]:
        """Finds what each loaded content names, and who names each content.

        Args:
            catalog: What loads from the project's files.
            files: The contents that have a file in the project.

        Returns:
            What each content names and who names each content, as lists of
            contents ordered by kind and id; only contents with a file in the
            project.
        """
        order = {kind: i for i, kind in enumerate(KINDS)}
        uses: dict[_Key, set[_Key]] = {}
        used_by: dict[_Key, set[_Key]] = defaultdict(set)
        for kind in KINDS:
            for content_id, definition in getattr(catalog, kind).items():
                here = (kind, content_id)
                nodes = (
                    walk_scenario(definition)
                    if kind == "scenarios"
                    else walk_content(definition)
                )
                named = {
                    (ref.kind, ref.id)
                    for node in nodes
                    for ref in node_refs(node)
                    if ref.kind in KINDS
                } & set(files)
                named.discard(here)
                uses[here] = named
                for other in named:
                    used_by[other].add(here)

        def ordered(keys: set[_Key]) -> list[_Key]:
            return sorted(keys, key=lambda key: (order[key[0]], key[1]))

        return (
            {key: ordered(value) for key, value in uses.items()},
            {key: ordered(value) for key, value in used_by.items()},
        )
