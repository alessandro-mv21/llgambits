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
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from src.studio.config import Settings
from src.studio.errors import StudioError

logger = logging.getLogger(__name__)

PROJECT_FILE = "project.json"
RECENT_FILE = ".studio.json"
MAX_RECENT = 10


class ProjectFile(BaseModel):
    """The contents of a project's `project.json`.

    Attributes:
        format: Version of the file format; always 1.
        name: Display name of the project, 1 to 80 characters.
        seed: Seed of the random numbers of the project's simulations.
    """

    format: Literal[1]
    name: str = Field(min_length=1, max_length=80)
    seed: int = 1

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

    def write(self, folder: Path) -> None:
        """Writes this file as the `project.json` of `folder`.

        The file is indented by two spaces and ends with a newline.
        """
        text = self.model_dump_json(indent=2) + "\n"
        (folder / PROJECT_FILE).write_text(text, encoding="utf-8")


def slugify(name: str) -> str:
    """Turns a project name into a folder name.

    The result is lowercase ASCII made of letters, digits and single hyphens:
    accents are dropped ("Café" gives "cafe") and every other run of
    characters becomes one hyphen, with none at either end.

    Args:
        name: The display name.

    Returns:
        The slug, empty when the name has no letter or digit.
    """
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")


class Workspace:
    """The projects directory, the recent list and the one open project.

    One workspace exists per application (`app.state.workspace`).

    Attributes:
        path: Absolute path of the open project, None while none is open.
        project_file: The `project.json` of the open project, None while none
            is open.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.path: Path | None = None
        self.project_file: ProjectFile | None = None

    @property
    def projects_dir(self) -> Path:
        """The folder that holds the studio's projects."""
        return self._settings.projects_dir

    def open(self, path: str | Path) -> Path:
        """Opens an existing project and moves it to the top of the recent list.

        Args:
            path: Folder of the project; `~` is expanded and the path made
                absolute.

        Returns:
            The absolute path of the project.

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
        self.path = folder
        self.project_file = project_file
        self._remember(folder)
        return folder

    def create(self, name: str) -> Path:
        """Creates an empty project in the projects directory and opens it.

        Args:
            name: Display name; the folder is its slug.

        Returns:
            The absolute path of the new project.

        Raises:
            StudioError: If the name has no letter or digit.
        """
        folder = self._new_folder(name)
        try:
            ProjectFile(format=1, name=name).write(folder)
            (folder / "content").mkdir()
            return self.open(folder)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    def copy_example(self, name: str) -> Path:
        """Copies the example project into a new folder and opens it.

        Args:
            name: Display name, written in the copy's `project.json`; the
                folder is its slug.

        Returns:
            The absolute path of the new project.

        Raises:
            StudioError: If the name has no letter or digit, or the example
                project is missing.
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

        The folder is `<slug>`, or `<slug>-2`, `<slug>-3`, ... when taken.
        """
        slug = slugify(name)
        if not slug:
            raise StudioError(
                "The name needs at least one letter or digit", field="name"
            )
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
