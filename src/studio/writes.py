"""Reading and writing content files, safely.

A save replaces a file the user may be editing with other tools, so it is
checked and it is atomic: a client says which version of the file it started
from (`base_hash`), and the save is refused when the file on disk is no longer
that version, unless the client forces it. The new text goes to a temporary
file in the same folder and replaces the old one in one step, so a crash leaves
either file whole.

The same care covers the operations on the library: a new content never
replaces a file, a rename that touches several files happens all or not at
all, and a deleted content goes to the project's trash (`.trash/<kind>/<id>--
<time>.json`) instead of being erased, from where it can be restored. Every
operation runs under the project's write lock.
"""

import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

from src.engine.catalog import KINDS, SINGULAR
from src.engine.content.refs import rename_references
from src.engine.content.writing import content_hash, format_document
from src.engine.defs.base import ID_PATTERN
from src.engine.replay import Replay, save_replay
from src.studio.assets import ASSETS_DIR
from src.studio.errors import StudioError
from src.studio.files import read_json_file
from src.studio.presentation import (
    PRESENTATION_FILE,
    format_presentation,
    rename_look,
)
from src.studio.project import (
    CONTENT_DIR,
    PROJECT_FILE,
    REPLAYS_DIR,
    TRASH_DIR,
    Entry,
    Kind,
    Project,
    ProjectFile,
    ProjectState,
)
from src.studio.templates import MAX_ID_LENGTH

_TRASH_TIME = "%Y%m%dT%H%M%SZ"
"""Time in the name of a trashed file: UTC, sortable, and with no character that a
file name cannot have on some systems (`:`)."""

_TRASH_NAME = re.compile(r"([^/\\\x00]+)--(\d{8}T\d{6}Z)\.json")
"""Name of a trashed file: the id, `--` and the time of the deletion. The id is
any file stem the library can hold, so not only a valid id (a file `Fire Bolt.json`
can be deleted), except one with a path separator (`/` or `\\`) or a NUL; the time
has a fixed form, so the split is at the last `--`. A stem that is `.` or `..`
is refused too, by `_parse_trash_name`."""


def require_open(project: Project, requested: str, path: str) -> None:
    """Refuses a request that was made for another project than the open one.

    A client sends the folder of the project it has open with every write, so
    that a page left open on a project the server has since closed cannot write
    into the one that replaced it. The check comes first, before anything is
    looked up.

    Args:
        project: The open project.
        requested: The project folder the client says it has open.
        path: What the request is about, for the error.

    Raises:
        StudioError: If `requested` is not the open project's folder (status
            409, `Another project is open: <name>`).
    """
    if requested != str(project.root):
        raise StudioError(
            f"Another project is open: {project.state().file.name}",
            status=409,
            path=path,
        )


def check_id(content_id: str, field: str, status: int = 400) -> None:
    """Checks that a text is an id: lowercase letters, digits and underscores.

    An id is also at most `MAX_ID_LENGTH` characters long, as it names a file.

    Args:
        content_id: The text to check.
        field: The request field it came from, for the error.
        status: The status of the error.

    Raises:
        StudioError: If it is not an id (status as given).
    """
    if re.fullmatch(ID_PATTERN, content_id) is None or len(content_id) > MAX_ID_LENGTH:
        raise StudioError(
            f'"{content_id}" is not an id: use up to {MAX_ID_LENGTH} lowercase '
            "letters, digits and underscores",
            status=status,
            field=field,
        )


def taken_error(kind: str, content_id: str, advice: str = "") -> StudioError:
    """Builds the error for a content whose id is already used.

    Args:
        kind: Kind of the content.
        content_id: Its id.
        advice: What to do about it, appended after a colon.

    Returns:
        A conflict (status 409) about the file the content would have.
    """
    message = f"A {SINGULAR[kind]} named {content_id} exists"
    return StudioError(
        f"{message}: {advice}" if advice else message,
        status=409,
        path=_relative(kind, content_id),
    )


def _relative(kind: str, content_id: str) -> str:
    """Names the file of a content, relative to the project folder."""
    return f"{CONTENT_DIR}/{kind}/{content_id}.json"


def _io_error(path: str, action: str, error: OSError) -> StudioError:
    """Builds the error for a file that cannot be read or changed.

    Args:
        path: The file, relative to the project folder.
        action: What could not be done, as in `cannot be <action>`.
        error: What the system said.

    Returns:
        A server error (status 500) that names the file.
    """
    return StudioError(
        f"{path} cannot be {action}: {error.strerror or error}",
        status=500,
        path=path,
    )


def _now() -> datetime:
    """Gives the current UTC time, to the second."""
    return datetime.now(UTC).replace(microsecond=0)


def _stage(path: Path, contents: str | bytes, like: Path | None) -> Path:
    """Writes a text or bytes to a new temporary file next to a file.

    The temporary file is in the same folder as `path` (the same filesystem,
    so moving it over `path` is atomic), is flushed to disk and does not end
    with `.json`, so the loader never reads it.

    Args:
        path: Absolute path of the file the text is meant for.
        contents: Bytes, or a text written as UTF-8 with the line ends it has.
        like: A file whose permissions the temporary file takes; None to keep
            the default ones.

    Returns:
        The path of the temporary file, which the caller moves or removes.

    Raises:
        OSError: If it cannot be written; no temporary file is then left.
    """
    descriptor, temporary = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(
                contents.encode("utf-8") if isinstance(contents, str) else contents
            )
            file.flush()
            os.fsync(file.fileno())
        if like is not None:
            shutil.copymode(like, temporary)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return Path(temporary)


def _replace(temporary: Path, path: Path) -> None:
    """Moves a temporary file over a path, and removes it if that fails."""
    try:
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def write_atomically(path: Path, text: str) -> None:
    """Replaces an existing file with a text, in one step.

    The text is written to a temporary file in the same folder, given the
    permissions of the file it replaces and moved over it; the temporary file
    is removed if anything fails.

    Args:
        path: Absolute path of the file to replace.
        text: The new contents, written as UTF-8 with the line ends it has.

    Raises:
        OSError: If the file cannot be written; it is then unchanged.
    """
    _replace(_stage(path, text, like=path), path)


def save_content(
    project: Project,
    entry: Entry,
    data: dict[str, Any],
    base_hash: str,
    force: bool,
) -> None:
    """Writes the data of a content over its file, in the stable form.

    The check of `base_hash` and the write happen under the project's write
    lock, so two saves of the same version cannot both pass. The hash is that
    of the file's text as it is on disk now, not as the project last loaded it.

    Args:
        project: The open project.
        entry: The content to save; its file must exist.
        data: The new document, as the client holds it; written as the stable
            form of `format_document` whether or not it is valid.
        base_hash: Hash (`content_hash`) of the text the client's edit started
            from.
        force: Whether to write even though the file is not that version.

    Raises:
        StudioError: If `data` has an `id` other than the entry's (status 400),
            has a number that is not JSON (status 400), the file no longer
            exists (status 404) or is not the version `base_hash` names and
            `force` is false (status 409), or the file cannot be read or
            written (status 500).
    """
    if "id" in data and data["id"] != entry.id:
        raise StudioError(
            "The id changes only through Rename", field="data.id", path=entry.path
        )
    try:
        text = format_document(entry.kind, data)
    except ValueError as error:
        raise StudioError(f"The data cannot be saved: {error}", field="data") from None
    path = project.root / entry.path
    with project.write_lock:
        try:
            current, _ = read_json_file(path)
        except FileNotFoundError:
            raise StudioError(
                f"{entry.path} no longer exists", status=404, path=entry.path
            ) from None
        except OSError as error:
            raise _io_error(entry.path, "read", error) from error
        if not force and content_hash(current) != base_hash:
            raise StudioError(
                f"{entry.path} changed on disk", status=409, path=entry.path
            )
        try:
            write_atomically(path, text)
        except OSError as error:
            raise _io_error(entry.path, "written", error) from error


def save_presentation(
    project: Project, data: dict[str, Any], base_hash: str, force: bool
) -> None:
    """Writes the presentation over its file, creating the file if need be.

    Like `save_content`, the check of `base_hash` and the write happen under
    the project's write lock, and the hash is that of the text on disk now. A
    file that does not exist counts as an empty text.

    Args:
        project: The open project.
        data: The new document, as the client holds it; written as the stable
            form of `format_presentation` whether or not it is valid.
        base_hash: Hash (`content_hash`) of the text the client's edit started
            from.
        force: Whether to write even though the file is not that version.

    Raises:
        StudioError: If the data has a number that is not JSON (status 400),
            the file is not the version `base_hash` names and `force` is false
            (status 409), or the file cannot be read or written (status 500).
    """
    try:
        text = format_presentation(data)
    except ValueError as error:
        raise StudioError(f"The data cannot be saved: {error}", field="data") from None
    path = project.root / PRESENTATION_FILE
    with project.write_lock:
        try:
            current, _ = read_json_file(path)
        except FileNotFoundError:
            current = ""
        except OSError as error:
            raise _io_error(PRESENTATION_FILE, "read", error) from error
        if not force and content_hash(current) != base_hash:
            raise StudioError(
                f"{PRESENTATION_FILE} changed on disk",
                status=409,
                path=PRESENTATION_FILE,
            )
        try:
            like = path if path.exists() else None
            _replace(_stage(path, text, like=like), path)
        except OSError as error:
            raise _io_error(PRESENTATION_FILE, "written", error) from error


def save_settings(project: Project, file: ProjectFile) -> None:
    """Writes the settings over the project's `project.json`.

    The file is replaced whole, in one step, under the project's write lock.

    Args:
        project: The open project.
        file: The new contents of `project.json`.

    Raises:
        StudioError: If the file cannot be written (status 500).
    """
    with project.write_lock:
        try:
            write_atomically(project.root / PROJECT_FILE, file.text())
        except OSError as error:
            raise _io_error(PROJECT_FILE, "written", error) from error


def save_asset(project: Project, name: str, data: bytes, replace: bool) -> None:
    """Writes an image of the project, creating the `assets/` folder if need be.

    Like a save, the file appears whole or not at all, and the check that
    the image does not exist yet and the write happen under the project's
    write lock.

    Args:
        project: The open project.
        name: The image name, already checked.
        data: The image, already checked.
        replace: Whether an image of that name may be overwritten.

    Raises:
        StudioError: If an image of that name exists and `replace` is false
            (status 409), or the file cannot be written (status 500).
    """
    relative = f"{ASSETS_DIR}/{name}"
    path = project.root / relative
    with project.write_lock:
        if path.exists() and not replace:
            raise StudioError(
                f"An image named {name} exists", status=409, path=relative
            )
        try:
            path.parent.mkdir(exist_ok=True)
            like = path if path.is_file() else None
            _replace(_stage(path, data, like=like), path)
        except OSError as error:
            raise _io_error(relative, "written", error) from error


def save_replay_file(
    project: Project, name: str, replay: Replay, replace: bool
) -> None:
    """Writes a replay of the project, creating the `replays/` folder if need be.

    The file is written by the engine's `save_replay` to a temporary file and
    moved into place, so it appears whole or not at all; the check that it does
    not exist yet and the write happen under the project's write lock.

    Args:
        project: The open project.
        name: The name of the replay, already checked.
        replay: The replay.
        replace: Whether a replay of that name may be overwritten.

    Raises:
        StudioError: If a replay of that name exists and `replace` is false
            (status 409), or the file cannot be written (status 500).
    """
    relative = f"{REPLAYS_DIR}/{name}.json"
    path = project.root / relative
    with project.write_lock:
        if path.exists() and not replace:
            raise StudioError(f"{name} already exists", status=409, path=relative)
        try:
            path.parent.mkdir(exist_ok=True)
            temporary = _stage(path, "", like=path if path.is_file() else None)
            try:
                save_replay(replay, temporary)
            except BaseException:
                temporary.unlink(missing_ok=True)
                raise
            _replace(temporary, path)
        except OSError as error:
            raise _io_error(relative, "written", error) from error


def create_content(project: Project, kind: str, content_id: str, text: str) -> None:
    """Writes the file of a new content, which must not exist yet.

    The folder of the kind is created if the project has none. Like a save, the
    file appears whole or not at all.

    Args:
        project: The open project.
        kind: Kind of the content, a key of `KINDS`.
        content_id: Its id, already checked.
        text: The contents of the file.

    Raises:
        StudioError: If a file with that id exists (status 409), or the file
            cannot be written (status 500).
    """
    relative = _relative(kind, content_id)
    path = project.root / relative
    with project.write_lock:
        if path.exists():
            raise taken_error(kind, content_id)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            _replace(_stage(path, text, like=None), path)
        except OSError as error:
            raise _io_error(relative, "written", error) from error


@dataclass(frozen=True)
class Rewrite:
    """A content file and the text it is to be written with.

    Attributes:
        entry: The file, as the project lists it.
        original: Its text as it is on disk now.
        text: What it is to hold.
    """

    entry: Entry
    original: str
    text: str


@dataclass(frozen=True)
class PresentationRewrite:
    """The presentation file and the text it is to be written with.

    Attributes:
        original: Its text as it is on disk now.
        text: What it is to hold.
    """

    original: str
    text: str


@dataclass(frozen=True)
class RenamePlan:
    """What renaming a content changes in the project.

    Attributes:
        moved: The renamed file: its entry is the old one and its `text` is
            what goes under the new name (new `id`, references to itself
            rewritten).
        rewrites: The other files whose references change, ordered as the
            library lists them.
        unreadable: The files that cannot be followed because they do not
            load as a definition (not valid JSON, or not a valid content) and
            whose text has the old id as a string (`"burn"`, or a key), or
            cannot be read: they may name the content, and a rename leaves them
            as they are.
        presentation: The presentation file with the look of the content moved
            to its new id; None when the file has no look for the content.
        presentation_unreadable: Whether the presentation file is not valid
            JSON and has the old id as a string, so that it may have a look
            for the content, which a rename leaves where it is.
    """

    moved: Rewrite
    rewrites: list[Rewrite]
    unreadable: list[Entry]
    presentation: PresentationRewrite | None
    presentation_unreadable: bool


def rename_content(
    project: Project, state: ProjectState, entry: Entry, new_id: str, apply: bool
) -> RenamePlan:
    """Plans, and optionally does, the rename of a content.

    The rename moves the file to its new name with the new `id` inside and
    rewrites every reference to the old id in the other files; the look of the
    content in `presentation.json`, if it has one, moves to the new id. Applying
    it is all or nothing: every new text is first written to a temporary file next
    to its target, then the files are replaced one after the other, the renamed
    file last and the old name removed after it; if anything fails, the files
    already replaced are written back as they were, the new name is removed and
    no temporary file is left. Files that are not valid contents, and a
    presentation that is not valid JSON, are not touched (see
    `RenamePlan.unreadable` and `RenamePlan.presentation_unreadable`).

    Args:
        project: The open project.
        state: The state the request was answered from; the files to scan are
            those it lists, read as they are on disk now.
        entry: The content to rename.
        new_id: Its new id.
        apply: Whether to write the changes; false only plans them.

    Returns:
        The plan.

    Raises:
        StudioError: If `new_id` is not an id (status 400, field `new_id`), is
            the id of a file that exists, the content's own included (status
            409), the file of the content is not valid JSON (status 400), or a
            file cannot be read or written (status 500).
    """
    check_id(new_id, "new_id")
    with project.write_lock:
        new_path = project.root / _relative(entry.kind, new_id)
        if state.entry(entry.kind, new_id) is not None or new_path.exists():
            raise taken_error(entry.kind, new_id)
        plan = _plan_rename(project, state, entry, new_id)
        if apply:
            _apply_rename(project, plan, new_path)
    return plan


def _plan_rename(
    project: Project, state: ProjectState, entry: Entry, new_id: str
) -> RenamePlan:
    """Finds what a rename changes; see `rename_content`."""
    rewrites: list[Rewrite] = []
    unreadable: list[Entry] = []
    for other in state.entries:
        if (other.kind, other.id) == (entry.kind, entry.id):
            continue
        text = None
        try:
            text, data = read_json_file(project.root / other.path)
            if data is None:
                raise ValueError("not valid JSON")
            renamed = rename_references(other.kind, data, entry.kind, entry.id, new_id)
        except OSError, ValueError:
            if text is None or json.dumps(entry.id, ensure_ascii=False) in text:
                unreadable.append(other)
            continue
        if renamed is not None:
            rewrites.append(Rewrite(other, text, format_document(other.kind, renamed)))
    try:
        text, data = read_json_file(project.root / entry.path)
    except OSError as error:
        raise _io_error(entry.path, "read", error) from error
    if not isinstance(data, dict):
        raise StudioError(
            f"{entry.path} is not a JSON object, so it cannot be renamed",
            path=entry.path,
        )
    try:
        renamed = rename_references(entry.kind, data, entry.kind, entry.id, new_id)
    except ValueError:
        renamed = None
    if isinstance(renamed, dict):
        data = renamed
    if "id" in data:
        data = data | {"id": new_id}
    moved = Rewrite(entry, text, format_document(entry.kind, data))
    presentation, presentation_unreadable = _plan_presentation(project, entry, new_id)
    return RenamePlan(
        moved, rewrites, unreadable, presentation, presentation_unreadable
    )


def _plan_presentation(
    project: Project, entry: Entry, new_id: str
) -> tuple[PresentationRewrite | None, bool]:
    """Finds how a rename changes the presentation; see `rename_content`.

    A presentation that is missing or has no look for the content is left as
    it is. So is one that is not valid JSON, which is reported as unreadable
    when its text has the old id as a string.

    Returns:
        The rewrite of the file, None when it does not change; and whether the
        file is unreadable.
    """
    try:
        text, data = read_json_file(project.root / PRESENTATION_FILE)
    except FileNotFoundError:
        return None, False
    except OSError as error:
        raise _io_error(PRESENTATION_FILE, "read", error) from error
    if data is None:
        return None, json.dumps(entry.id, ensure_ascii=False) in text
    renamed = rename_look(data, entry.kind, entry.id, new_id)
    if renamed is None:
        return None, False
    return PresentationRewrite(text, format_presentation(renamed)), False


def _apply_rename(project: Project, plan: RenamePlan, new_path: Path) -> None:
    """Writes a rename, all or nothing; see `rename_content`."""
    root = project.root
    old_path = root / plan.moved.entry.path
    others = [
        (root / rewrite.entry.path, rewrite.text, rewrite.original)
        for rewrite in plan.rewrites
    ]
    if plan.presentation is not None:
        others.append(
            (
                root / PRESENTATION_FILE,
                plan.presentation.text,
                plan.presentation.original,
            )
        )
    targets = [target for target, _, _ in others] + [new_path]
    texts = [text for _, text, _ in others] + [plan.moved.text]
    staged: list[Path] = []
    replaced = 0
    failed = old_path
    try:
        for target, text in zip(targets, texts, strict=True):
            failed = target
            like = old_path if target == new_path else target
            staged.append(_stage(target, text, like=like))
        for temporary, target in zip(staged, targets, strict=True):
            failed = target
            os.replace(temporary, target)
            replaced += 1
        failed = old_path
        old_path.unlink()
    except BaseException as error:
        for temporary in staged:
            temporary.unlink(missing_ok=True)
        if replaced == len(targets):
            new_path.unlink(missing_ok=True)
        stuck = []
        for target, _, original in others[:replaced]:
            try:
                write_atomically(target, original)
            except OSError:
                stuck.append(target.relative_to(root).as_posix())
        if not isinstance(error, OSError):
            raise
        raised = _io_error(failed.relative_to(root).as_posix(), "changed", error)
        if stuck:
            raised.details = "These files could not be put back: " + ", ".join(stuck)
        raise raised from error


def move_to_trash(project: Project, entry: Entry) -> str:
    """Moves a content file to the trash, from where it can be restored.

    The file goes to `.trash/<kind>/<id>--<UTC time>.json`, the time written as
    `20261217T101500Z`. If that name is taken in the trash, by this kind or any
    other, the time is moved on by a second until it is free, so that a name
    always tells one file.

    Args:
        project: The open project.
        entry: The content to delete.

    Returns:
        The name of the file in the trash, the `entry` of the trash.

    Raises:
        StudioError: If the file no longer exists (status 404) or cannot be
            moved (status 500).
    """
    return trash_file(project, entry.path, entry.kind, entry.id)


def trash_file(project: Project, relative: str, folder: str, file_id: str) -> str:
    """Moves a file of the project to `.trash/<folder>/<id>--<UTC time>.json`.

    The name is made as `move_to_trash` makes it, and is free in every folder of
    the trash (the kinds and the replays).

    Args:
        project: The open project.
        relative: The file, relative to the project folder.
        folder: Folder of the trash that receives it: a kind or `REPLAYS_DIR`.
        file_id: The id the trashed name starts with.

    Returns:
        The name of the file in the trash.

    Raises:
        StudioError: If the file no longer exists (status 404) or cannot be
            moved (status 500).
    """
    source = project.root / relative
    trash = project.root / TRASH_DIR
    with project.write_lock:
        if not source.exists():
            raise StudioError(f"{relative} no longer exists", status=404, path=relative)
        moment = _now()
        while True:
            name = f"{file_id}--{moment.strftime(_TRASH_TIME)}.json"
            if not any(
                (trash / other / name).exists() for other in (*KINDS, REPLAYS_DIR)
            ):
                break
            moment += timedelta(seconds=1)
        target = trash / folder / name
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, target)
        except OSError as error:
            raise _io_error(relative, "moved to the trash", error) from error
    return name


@dataclass(frozen=True)
class TrashItem:
    """A deleted content in the trash.

    Attributes:
        entry: Name of its file in the trash, `<id>--<time>.json`.
        kind: Kind of content, from the folder of the file.
        id: The id it had.
        name: The `name` the file gives; None if it is not valid JSON or has no
            `name` that is a string.
        deleted_at: When it was deleted, in UTC.
    """

    entry: str
    kind: Kind
    id: str
    name: str | None
    deleted_at: datetime


def _parse_trash_name(name: str) -> tuple[str, datetime] | None:
    """Reads the id and the time of deletion from the name of a trashed file.

    Returns:
        Both, or None if the name is not that of a file that `move_to_trash`
        makes.
    """
    found = _TRASH_NAME.fullmatch(name)
    if found is None or found[1] in (".", ".."):
        return None
    try:
        moment = datetime.strptime(found[2], _TRASH_TIME).replace(tzinfo=UTC)
    except ValueError:
        return None
    return found[1], moment


def list_trash(project: Project) -> list[TrashItem]:
    """Lists the deleted contents, newest first.

    Only files that `move_to_trash` could have made are listed: in the folder of
    a kind, with a name of the form `<id>--<time>.json`.

    Args:
        project: The open project.

    Returns:
        The items, ordered by time of deletion and then name, latest first.
    """
    items = []
    for kind in KINDS:
        folder = project.root / TRASH_DIR / kind
        if not folder.is_dir():
            continue
        for path in folder.glob("*.json"):
            parsed = _parse_trash_name(path.name)
            if parsed is None or not path.is_file():
                continue
            try:
                _, data = read_json_file(path)
            except OSError:
                data = None
            name = data.get("name") if isinstance(data, dict) else None
            items.append(
                TrashItem(
                    path.name,
                    cast(Kind, kind),
                    parsed[0],
                    name if isinstance(name, str) else None,
                    parsed[1],
                )
            )
    return sorted(items, key=lambda item: (item.deleted_at, item.entry), reverse=True)


def restore_from_trash(project: Project, entry: str) -> tuple[str, str]:
    """Moves a deleted content back to the library.

    Args:
        project: The open project.
        entry: Name of the file in the trash. Only a name of the form
            `<id>--<time>.json` is looked up, so no value reaches outside the
            trash.

    Returns:
        The kind and the id of the restored content.

    Raises:
        StudioError: If the trash has no such file (status 404), a content with
            that id exists again (status 409), or the file cannot be moved
            (status 500).
    """
    parsed = _parse_trash_name(entry)
    with project.write_lock:
        source = None
        if parsed is not None:
            candidates = (project.root / TRASH_DIR / kind / entry for kind in KINDS)
            source = next((path for path in candidates if path.is_file()), None)
        if parsed is None or source is None:
            raise StudioError(f'No trashed content named "{entry}"', status=404)
        kind, content_id = source.parent.name, parsed[0]
        target = project.root / _relative(kind, content_id)
        if target.exists():
            raise taken_error(kind, content_id, "rename it first")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, target)
        except OSError as error:
            raise _io_error(_relative(kind, content_id), "restored", error) from error
    return kind, content_id
