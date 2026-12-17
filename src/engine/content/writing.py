"""Writing content files back, in one stable form.

Every save of a content goes through `format_document`, so a file only changes
where its content does: the same data always gives the same text, whoever wrote
the data and in whatever order. `content_hash` names a text, so a client that
read a file can tell whether it was changed since.

The form of a file:

- **Keys.** For a document that is valid, the keys are those of the model, in
  the order of its fields (the order of its schema, see `schema_for`): `format`,
  `id` and `name` first, an entry of effects with its `effect` before the rest.
  The keys use the names of the files (`if`, `not`, `from`). The one exception
  is `type`, which comes first in every object that has it, so an effect reads
  `{"type": "gain_resource", "resource": "ap", "amount": 1}` whatever the
  fields it inherits.
- **Defaults.** A field whose value is its default is left out, so a file says
  only what is not obvious. `format`, `id`, `name` and every other field
  without a default are always written, and with them whatever a union needs in
  order to tell its member (`type` of an effect, `quantity` of a quantity, the
  key of a condition): none of them has a default.
- **Invalid data.** A document that does not validate is written as it is,
  with its keys in the order given, so half-edited work can be saved.
- **Layout.** Two spaces of indentation; non-ASCII characters as they are; a
  final newline. An object or a list is written on one line, `{"a": 1, "b": 2}`
  and `[1, 2]`, if the whole line fits in `LINE_WIDTH` characters: the
  indentation, the key it is the value of, the text and the comma that follows
  it unless it is the last item. Otherwise it is broken, one item per line one
  level deeper, and each item decides again. The document itself is always
  broken, and empty containers are `{}` and `[]`.
- **Numbers.** Only finite ones: `NaN` and `Infinity` are not JSON, and Python's
  `json.loads` reads them all the same, so they can arrive in a request.
"""

import hashlib
import json
from typing import Any

from pydantic import ValidationError

from src.engine.catalog import parse_content

LINE_WIDTH = 88
"""Longest line that still holds a whole object or list written on one line."""

INDENT = 2
"""Spaces added by each level of a broken object or list."""


def _flat(value: object) -> str:
    """Writes a value on one line.

    Args:
        value: Any JSON value.

    Returns:
        Its JSON text, with `, ` between items and `: ` after keys.

    Raises:
        ValueError: If a number in it is not finite.
    """
    try:
        return json.dumps(value, ensure_ascii=False, allow_nan=False)
    except ValueError as error:
        raise ValueError(f"not JSON: {error}") from None


def _type_first(value: Any) -> Any:
    """Moves the key `type` to the front of every object that has one.

    Args:
        value: Any JSON value.

    Returns:
        The value with its objects rebuilt (the others as they are); the other
        keys keep their order.
    """
    if isinstance(value, list):
        return [_type_first(item) for item in value]
    if isinstance(value, dict):
        rest = {key: _type_first(item) for key, item in value.items()}
        return {"type": rest.pop("type"), **rest} if "type" in rest else rest
    return value


def _layout(value: object, indent: int, lead: str, comma: bool, top: bool) -> str:
    """Lays out a value, on one line if it fits and broken otherwise.

    Args:
        value: Any JSON value.
        indent: Column its line starts at.
        lead: What precedes the value on its line after the indentation: the
            key and its colon, or nothing for the item of a list.
        comma: Whether a comma follows the value on its line.
        top: Whether this is the document, which is always broken.

    Returns:
        The text, whose first line is meant to continue `lead` and whose
        other lines are already indented.
    """
    text = _flat(value)
    if not isinstance(value, dict | list) or not value:
        return text
    if not top and indent + len(lead) + len(text) + comma <= LINE_WIDTH:
        return text
    inner = indent + INDENT
    items = value.items() if isinstance(value, dict) else enumerate(value)
    last = len(value) - 1
    lines = []
    for position, (key, item) in enumerate(items):
        head = f"{_flat(key)}: " if isinstance(value, dict) else ""
        body = _layout(item, inner, head, position < last, False)
        lines.append(f"{' ' * inner}{head}{body}")
    opening, closing = ("{", "}") if isinstance(value, dict) else ("[", "]")
    return f"{opening}\n{',\n'.join(lines)}\n{' ' * indent}{closing}"


def format_document(kind: str, data: object) -> str:
    """Writes the data of a content file in the stable form of the files.

    A document that validates as `kind` is written from its model: by file
    names, in the order of the fields, without the fields at their default. Any
    other data is written as given. See the module for the layout.

    Args:
        kind: A kind of content, a key of `KINDS`.
        data: The document; any JSON value, as `json.loads` gives it.

    Returns:
        The text of the file, ending with a newline. Invalid data is never a
        reason to fail.

    Raises:
        ValueError: If a number in the data is `NaN` or infinite, which is not
            JSON (`not JSON: ...`); the only data it refuses.
        KeyError: If `kind` is not a key of `KINDS`.
    """
    try:
        content = parse_content(kind, data)
    except ValidationError, RecursionError:
        value = data
    else:
        value = _type_first(
            content.model_dump(mode="json", by_alias=True, exclude_defaults=True)
        )
    return format_json(value)


def format_json(value: object) -> str:
    """Writes any JSON value in the layout of the files.

    This is the layout of `format_document` (see the module) without any rule
    about keys or defaults: the value is written as given. It is the layout of
    the studio's own files, which are not contents.

    Args:
        value: Any JSON value, as `json.loads` gives it.

    Returns:
        The text, ending with a newline.

    Raises:
        ValueError: If a number in the value is `NaN` or infinite, which is not
            JSON (`not JSON: ...`).
    """
    return _layout(value, 0, "", False, True) + "\n"


def content_hash(text: str) -> str:
    """Names a version of a file by its text.

    Args:
        text: The text of the file, as written by `format_document`.

    Returns:
        The first 16 hexadecimal digits of the SHA-256 of its UTF-8 encoding.
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
