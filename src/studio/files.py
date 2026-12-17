"""Reading the files of a project."""

import json
from pathlib import Path
from typing import Any


def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} is not valid JSON")


def read_json_file(path: Path) -> tuple[str, Any | None]:
    """Reads a JSON file of the project.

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
