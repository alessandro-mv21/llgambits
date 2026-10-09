"""Rules shared by every kind of content file: errors, ids and catalogs.

Each content item (a skill, a scenario) is a JSON file named after its id. A
catalog is the union of a project directory, under version control, and a
user directory, written by the editors.
"""

import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[2]
"""Root of the repository, containing content/ and user/."""

CONTENT_ROOT = ROOT / "content"
"""Content of the project, under version control; one subdirectory per kind."""

USER_ROOT = ROOT / "user"
"""Content written by the editors, not under version control."""

ID_PATTERN = r"^[a-z0-9_]+$"
"""Allowed content IDs; an ID is also the name of the item's file."""


class ContentFileError(ValueError):
    """A content file cannot be read, or a content item cannot be written.

    Attributes:
        path: The file involved.
        field: Location of the problem inside the file, such as
            "effects[0].max_hp_percent"; empty when it concerns the whole file.
        reason: What is wrong.
    """

    def __init__(self, path: Path, field: str, reason: str) -> None:
        """Store the location and build the message "path: field: reason".

        Args:
            path: The file involved.
            field: Location of the problem inside the file, or empty.
            reason: What is wrong.
        """
        self.path = path
        self.field = field
        self.reason = reason
        location = f"{path}: {field}" if field else str(path)
        super().__init__(f"{location}: {reason}")


def field_path(loc: tuple[str | int, ...], tagged: Iterable[str] = ()) -> str:
    """Turn a pydantic error location into a field path of the file.

    ("effects", 0, "effect", "heal", "max_hp_percent") becomes
    "effects[0].effect.max_hp_percent": the "type" that pydantic inserts after
    a tagged field, or after an index of a tagged list, is left out.

    Args:
        loc: The location reported by pydantic.
        tagged: Names of the fields, or of the lists, whose objects have a
            "type" field.

    Returns:
        The field path, empty for the whole file.
    """
    names = set(tagged)
    path = ""
    for index, part in enumerate(loc):
        if isinstance(part, int):
            path += f"[{part}]"
        elif (index >= 1 and loc[index - 1] in names) or (
            index >= 2 and loc[index - 2] in names and isinstance(loc[index - 1], int)
        ):
            continue
        else:
            path += f".{part}" if path else part
    return path


def validation_error(
    path: Path, error: ValidationError, tagged: Iterable[str] = ()
) -> ContentFileError:
    """Describe the first problem found by pydantic, with the value found.

    Args:
        path: The file being read or written.
        error: The pydantic error.
        tagged: Names of the fields, or of the lists, whose objects have a
            "type" field; see field_path.

    Returns:
        The error, ready to be raised.
    """
    first = error.errors()[0]
    reason = first["msg"]
    value = first.get("input")
    # The input is the parent object for a missing field, the whole text for
    # invalid JSON: only single values are shown
    if first["type"] not in ("missing", "json_invalid") and not isinstance(
        value, dict | list
    ):
        reason += f", found {json.dumps(value, ensure_ascii=False)}"
    return ContentFileError(path, field_path(first["loc"], tagged), reason)


def read_text(path: Path) -> str:
    """Read a content file as UTF-8 text.

    Raises:
        ContentFileError: If the file cannot be read.
    """
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise ContentFileError(path, "", f"cannot be read: {error.strerror}") from error


def check_id_matches_file(path: Path, item_id: str) -> None:
    """Check that an item's id is the name of its file without extension.

    Raises:
        ContentFileError: If they differ.
    """
    if item_id != path.stem:
        raise ContentFileError(path, "id", f"must match the file name {path.stem!r}")


def write_text(path: Path, text: str) -> None:
    """Write a content file, creating its directory if missing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")


class Identified(Protocol):
    """Anything with an id, such as a skill or a scenario definition."""

    @property
    def id(self) -> str:
        """The item's unique identifier."""
        ...


def load_catalog[T: Identified](
    directories: Iterable[Path], load: Callable[[Path], T]
) -> tuple[list[T], list[ContentFileError]]:
    """Read every content file in some directories, collecting errors.

    Files are read in directory order, then by name; missing directories and
    files without the .json extension are skipped. When several files define
    the same id, each of them is reported and none is loaded.

    Args:
        directories: The directories to read.
        load: Reads one file, raising ContentFileError when it is invalid.

    Returns:
        The valid items and the errors of the other files.
    """
    loaded: list[tuple[Path, T]] = []
    errors: list[ContentFileError] = []
    for directory in directories:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.json")):
            try:
                loaded.append((path, load(path)))
            except ContentFileError as error:
                errors.append(error)

    paths_by_id: dict[str, list[Path]] = {}
    for path, item in loaded:
        paths_by_id.setdefault(item.id, []).append(path)
    items = []
    for path, item in loaded:
        paths = paths_by_id[item.id]
        if len(paths) == 1:
            items.append(item)
            continue
        others = ", ".join(str(other) for other in paths if other != path)
        errors.append(ContentFileError(path, "id", f"also defined in {others}"))
    return items, errors


def load_catalog_or_raise[T: Identified](
    directories: Iterable[Path], load: Callable[[Path], T]
) -> list[T]:
    """Read every content file in some directories, failing on any invalid file.

    Args:
        directories: The directories to read.
        load: Reads one file, raising ContentFileError when it is invalid.

    Returns:
        The items, when every file is valid.

    Raises:
        ExceptionGroup: With one ContentFileError per invalid file.
    """
    items, errors = load_catalog(directories, load)
    if errors:
        raise ExceptionGroup("invalid content files", errors)
    return items
