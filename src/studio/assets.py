"""The images of a project: what a name and a file must be to be one.

The images live in the `assets/` folder of the project, all in that one folder.
A name is the only control on the path of a file the API reads or writes, so it
is checked before the file system is touched: lowercase letters, digits, `-`
and `_` (1 to 64 of them) and then one of the four extensions. The bytes must
start as the format the extension names, and the content type a request
declares must be that format's: a client cannot dress one format as another,
and the server does not vouch for what it serves beyond that.
"""

import re
from pathlib import Path

from src.studio.errors import StudioError

ASSETS_DIR = "assets"
"""Folder of the project, next to `content/`, that holds its images."""

MAX_SIZE = 2 * 1024 * 1024
"""The most bytes an image may have: 2 MiB."""

NAME_RULE = re.compile(r"[a-z0-9_-]{1,64}\.(png|jpg|jpeg|webp)")
"""A valid image name; the extension is the one group."""

CONTENT_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
}
"""The content type of each extension."""

_NAME_ADVICE = (
    "use 1 to 64 lowercase letters, digits, - and _, then .png, .jpg, .jpeg or .webp"
)


def content_type_of(name: str) -> str:
    """Checks an image name and gives the content type its extension means.

    Args:
        name: The name, as it came in the request.

    Returns:
        The content type: `image/png`, `image/jpeg` or `image/webp`.

    Raises:
        StudioError: If the name is not one the rule allows (status 400).
    """
    found = NAME_RULE.fullmatch(name)
    if found is None:
        raise StudioError(
            f'"{name}" is not an image name: {_NAME_ADVICE}', field="name"
        )
    return CONTENT_TYPES[found.group(1)]


def check_content_type(name: str, declared: str | None) -> None:
    """Checks that a request is sent as the image type its name says.

    Args:
        name: The image name.
        declared: The `Content-Type` header of the request, None if it has
            none; parameters after `;` are ignored.

    Raises:
        StudioError: If the name breaks the rule, or the declared type is not
            the one the name's extension means (status 400).
    """
    expected = content_type_of(name)
    given = (declared or "").partition(";")[0].strip().lower()
    if given != expected:
        raise StudioError(
            f"{name} is sent as {given or 'no content type'}, not as {expected}",
            path=f"{ASSETS_DIR}/{name}",
        )


def check_bytes(name: str, data: bytes) -> None:
    """Checks that the bytes of an image start as the format its name says.

    Args:
        name: The image name, already checked.
        data: The image.

    Raises:
        StudioError: If they do not (status 400).
    """
    expected = content_type_of(name)
    if not _starts_like(expected, data):
        raise StudioError(
            f"{name} is not a {expected.removeprefix('image/').upper()} image",
            path=f"{ASSETS_DIR}/{name}",
        )


def _starts_like(content_type: str, data: bytes) -> bool:
    """Tells whether bytes begin as a format does (its magic bytes)."""
    match content_type:
        case "image/png":
            return data.startswith(b"\x89PNG\r\n\x1a\n")
        case "image/jpeg":
            return data.startswith(b"\xff\xd8\xff")
        case _:
            return data[:4] == b"RIFF" and data[8:12] == b"WEBP"


def asset_path(root: Path, name: str) -> Path | None:
    """Finds the file of an image.

    Args:
        root: Absolute path of the project folder.
        name: An image name, already checked by `content_type_of`.

    Returns:
        The path, None if there is no such regular file or it is a link to
        somewhere outside the `assets/` folder.
    """
    folder = root / ASSETS_DIR
    path = folder / name
    if not path.is_file() or not path.resolve().is_relative_to(folder.resolve()):
        return None
    return path


def asset_files(root: Path) -> list[Path]:
    """Lists the image files of a project.

    Args:
        root: Absolute path of the project folder.

    Returns:
        The files of `assets/` whose names the rule allows and that
        `asset_path` finds, sorted by name; empty when the project has no
        `assets/` folder. Anything else in the folder (a half-written file
        among them) is not an image.
    """
    folder = root / ASSETS_DIR
    if not folder.is_dir():
        return []
    found = (
        asset_path(root, entry.name)
        for entry in folder.iterdir()
        if NAME_RULE.fullmatch(entry.name)
    )
    return sorted(path for path in found if path is not None)
