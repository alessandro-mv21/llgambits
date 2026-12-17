"""Reading and writing content files, safely.

A save replaces a file the user may be editing with other tools, so it is
checked and it is atomic: a client says which version of the file it started
from (`base_hash`), and the save is refused when the file on disk is no longer
that version, unless the client forces it. The new text goes to a temporary
file in the same folder and replaces the old one in one step, so a crash leaves
either file whole.
"""

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from src.engine.content.writing import content_hash, format_document
from src.studio.errors import StudioError
from src.studio.project import Entry, Project


def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} is not valid JSON")


def read_content_file(path: Path) -> tuple[str, Any | None]:
    """Reads a content file.

    Args:
        path: Absolute path of the file.

    Returns:
        Its text, decoded as UTF-8 (bytes that are not valid appear as
        replacement characters), and the data it parses to; None for the data
        when the file is not valid UTF-8 or not valid JSON (`NaN` and the
        infinities included, which are not JSON).

    Raises:
        OSError: If the file cannot be read.
    """
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("utf-8", errors="replace"), None
    try:
        return text, json.loads(text, parse_constant=_reject_constant)
    except ValueError, RecursionError:
        return text, None


def write_atomically(path: Path, text: str) -> None:
    """Replaces an existing file with a text, in one step.

    The text is written to a temporary file in the same folder (the same
    filesystem, so the replacement is atomic), flushed to disk, given the
    permissions of the file it replaces and moved over it. The temporary file
    does not end with `.json`, so the loader never reads it, and it is removed
    if anything fails.

    Args:
        path: Absolute path of the file to replace.
        text: The new contents, written as UTF-8 with the line ends it has.

    Raises:
        OSError: If the file cannot be written; it is then unchanged.
    """
    descriptor, temporary = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        shutil.copymode(path, temporary)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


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
            current, _ = read_content_file(path)
        except FileNotFoundError:
            raise StudioError(
                f"{entry.path} no longer exists", status=404, path=entry.path
            ) from None
        except OSError as error:
            raise StudioError(
                f"{entry.path} cannot be read: {error.strerror or error}",
                status=500,
                path=entry.path,
            ) from error
        if not force and content_hash(current) != base_hash:
            raise StudioError(
                f"{entry.path} changed since it was read", status=409, path=entry.path
            )
        try:
            write_atomically(path, text)
        except OSError as error:
            raise StudioError(
                f"{entry.path} cannot be written: {error.strerror or error}",
                status=500,
                path=entry.path,
            ) from error
