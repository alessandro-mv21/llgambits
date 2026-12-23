"""Projects of the studio: their file, their folders and the open one.

A project is a folder with a `project.json` file and a `content/` folder. The
studio keeps its projects in one projects directory, together with
`.studio.json`, the record of the most recently opened projects.
"""

import json
import logging
import re
import shutil
import unicodedata
from pathlib import Path

from src.studio.batch import Batches
from src.studio.battles import BattleSessions
from src.studio.config import Settings
from src.studio.errors import StudioError
from src.studio.project import Project, ProjectFile

logger = logging.getLogger(__name__)

RECENT_FILE = ".studio.json"
MAX_RECENT = 10


def seed_example(settings: Settings) -> None:
    """Puts a copy of the example project in the projects directory if missing.

    The copy is the folder `<projects_dir>/<name of the example's folder>`
    (`sampler` for `examples/sampler`), with the example's own name. A folder
    of that name that already exists is left as it is, changed or not, so the
    user's edits survive every start; one the user deleted comes back at the
    next start. Nothing happens when the example itself is missing.

    Args:
        settings: Where the example and the projects directory are.
    """
    example_dir = settings.example_dir
    folder = settings.projects_dir / example_dir.name
    if not example_dir.is_dir() or folder.exists():
        return
    try:
        shutil.copytree(example_dir, folder)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def slugify(name: str) -> str:
    """Turns a project name into a folder name.

    The result is lowercase ASCII made of letters, digits and single hyphens:
    accents are dropped ("Café" gives "cafe") and every other run of
    characters becomes one hyphen, with none at either end. A name left with
    nothing ("日本", "!!!") gives `project`.

    Args:
        name: The display name.

    Returns:
        The slug; `project` when the name has no ASCII letter or digit.
    """
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    return slug or "project"


class Workspace:
    """The projects directory, the recent list and the one open project.

    One workspace exists per application (`app.state.workspace`).

    Attributes:
        project: The open project, None while none is open.
        battles: The battles being played from the open project; they are
            forgotten when another project is opened.
        batches: The batches of the open project; they are cancelled and
            forgotten when another project is opened.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.project: Project | None = None
        self.battles = BattleSessions()
        self.batches = Batches()

    @property
    def projects_dir(self) -> Path:
        """The folder that holds the studio's projects."""
        return self._settings.projects_dir

    def open(self, path: str | Path) -> Project:
        """Opens an existing project and moves it to the top of the recent list.

        Args:
            path: Folder of the project; `~` is expanded and the path made
                absolute.

        Returns:
            The project, now the open one.

        Raises:
            StudioError: If there is no such folder (status 404), or it is not
                a valid project (status 400).
        """
        try:
            folder = Path(path).expanduser().resolve()
        except RuntimeError, ValueError:  # unknown `~user`, null character
            raise StudioError(
                f"No folder at {path}", status=404, path=str(path)
            ) from None
        if not folder.is_dir():
            raise StudioError(f"No folder at {folder}", status=404, path=str(folder))
        project_file = ProjectFile.read(folder)
        self.project = Project(folder, project_file)
        self.battles.clear()
        self.batches.clear()
        self._remember(folder)
        return self.project

    def current(self) -> Project:
        """Gives the open project, brought up to date with the files on disk.

        Returns:
            The open project, refreshed.

        Raises:
            StudioError: If no project is open (status 409).
        """
        if self.project is None:
            raise StudioError("No project is open", status=409)
        self.project.refresh()
        return self.project

    def create(self, name: str) -> Project:
        """Creates an empty project in the projects directory and opens it.

        Args:
            name: Display name; the folder is its slug.

        Returns:
            The new project, now the open one.

        """
        folder = self._new_folder(name)
        try:
            ProjectFile(format=1, name=name).write(folder)
            (folder / "content").mkdir()
            return self.open(folder)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    def copy_example(self, name: str) -> Project:
        """Copies the example project into a new folder and opens it.

        Args:
            name: Display name, written in the copy's `project.json`; the
                folder is its slug.

        Returns:
            The new project, now the open one.

        Raises:
            StudioError: If the example project is missing.
        """
        example_dir = self._settings.example_dir
        if not example_dir.is_dir():
            raise StudioError(
                f"The example project is missing at {example_dir}",
                status=500,
                path=str(example_dir),
            )
        folder = self._new_folder(name)
        try:
            shutil.copytree(example_dir, folder, dirs_exist_ok=True)
            example = ProjectFile.read(folder)
            example.model_copy(update={"name": name}).write(folder)
            return self.open(folder)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    def list_projects(self) -> list[tuple[str, Path]]:
        """Lists the valid projects of the projects directory.

        Returns:
            `(name, path)` pairs sorted by name, ignoring case. Folders
            without a valid `project.json` are left out.
        """
        found = []
        if self.projects_dir.is_dir():
            for folder in self.projects_dir.iterdir():
                if (entry := self._describe(folder)) is not None:
                    found.append(entry)
        return sorted(found, key=lambda entry: (entry[0].lower(), str(entry[1])))

    def recent_projects(self) -> list[tuple[str, Path]]:
        """Lists the recently opened projects, the latest first.

        Returns:
            `(name, path)` pairs. Folders that no longer hold a valid project
            are left out.
        """
        found = []
        for path in self._load_recent():
            if (entry := self._describe(path)) is not None:
                found.append(entry)
        return found

    def _describe(self, folder: Path) -> tuple[str, Path] | None:
        """Gives `(name, folder)` for a valid project, else None."""
        if not folder.is_dir():
            return None
        try:
            return ProjectFile.read(folder).name, folder
        except StudioError:
            return None

    def _new_folder(self, name: str) -> Path:
        """Creates and returns a free folder named after `name`.

        The folder is `<slug>`, or `<slug>-2`, `<slug>-3`, ... when taken; a
        name without ASCII letters or digits has the slug `project`.
        """
        slug = slugify(name)
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        number = 1
        while True:
            folder = self.projects_dir / (slug if number == 1 else f"{slug}-{number}")
            try:
                folder.mkdir()
            except FileExistsError:
                number += 1
            else:
                return folder

    def _load_recent(self) -> list[Path]:
        """Reads the recent list; a missing or invalid record counts as empty."""
        try:
            data = json.loads((self.projects_dir / RECENT_FILE).read_text("utf-8"))
            entries = data["recent"]
        except OSError, ValueError, KeyError, TypeError:
            return []
        if not isinstance(entries, list):
            return []
        return [Path(entry) for entry in entries if isinstance(entry, str)]

    def _remember(self, folder: Path) -> None:
        """Puts `folder` first in the recent record, keeping the latest ten.

        A record that cannot be written is logged and skipped: the recent list
        is a convenience and must not fail an open.
        """
        recent = [folder] + [p for p in self._load_recent() if p != folder]
        record = {"recent": [str(p) for p in recent[:MAX_RECENT]]}
        text = json.dumps(record, indent=2) + "\n"
        try:
            self.projects_dir.mkdir(parents=True, exist_ok=True)
            (self.projects_dir / RECENT_FILE).write_text(text, encoding="utf-8")
        except OSError:
            logger.warning("Cannot save the recent projects", exc_info=True)
