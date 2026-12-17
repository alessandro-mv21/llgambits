"""How things look on the board: the model and the file `presentation.json`.

The presentation is the studio's own: the engine never reads it. It lives in
the project folder next to `project.json`, apart from the contents, and says
how a unit model, a status, an element or a zone is drawn (a colour, a shape,
an icon of the studio's set, a few letters, an image of `assets/`). Every value
is optional: a missing one means "the default look", which the browser
resolves. Its keys are ids of contents, but nothing checks that they exist, so
the look of a deleted content stays in the file and comes back with it.

A missing file is an empty presentation. A file that does not validate is not
refused: its entries are read one by one, those that are valid are kept and
each problem is reported with the path of its entry (`statuses.burn.colour`),
so that one typo costs one look, not all of them.
"""

import re
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from src.engine.content.errors import validation_problems
from src.engine.content.writing import content_hash, format_json
from src.engine.defs.base import ID_PATTERN, Id
from src.studio.files import read_json_file

PRESENTATION_FILE = "presentation.json"
"""The file, relative to the project folder."""

Colour = Annotated[str, StringConstraints(pattern=r"^#[0-9a-f]{6}$")]
"""A colour as `#rrggbb`, in lower case."""

Initials = Annotated[str, StringConstraints(min_length=1, max_length=3)]
Label = Annotated[str, StringConstraints(min_length=1, max_length=4)]

LOOK_MAPS = {
    "units": "units",
    "statuses": "statuses",
    "elements": "elements",
    "zones": "zones",
    "scenarios": "scenario_units",
}
"""The map of the file that holds the looks of each kind of content that has
them, by kind: the looks of a scenario's units are under the scenario's id."""


class _Look(BaseModel):
    """What the looks have in common: strict, no key that is not defined."""

    model_config = ConfigDict(extra="forbid", strict=True)


class TokenLook(_Look):
    """How a unit is drawn on the board.

    Attributes:
        shape: Outline of the token; None for the default.
        colour: Fill of the token; None for the default.
        icon: Name of an icon of the studio's set. Only checked to be a
            string: a name the browser does not know is shown as unknown.
        initials: One to three characters written on the token.
        sprite: An image of the project's `assets/` folder.
    """

    shape: Literal["circle", "square", "diamond", "hexagon", "triangle"] | None = None
    colour: Colour | None = None
    icon: str | None = None
    initials: Initials | None = None
    sprite: str | None = None


class BadgeLook(_Look):
    """How a status or an element is drawn.

    Attributes:
        colour: Colour of the badge; None for the default.
        label: One to four characters written on the badge.
        icon: Name of an icon of the studio's set (see `TokenLook.icon`).
    """

    colour: Colour | None = None
    label: Label | None = None
    icon: str | None = None


class ZoneLook(_Look):
    """How a zone is drawn over the cells it covers.

    Attributes:
        colour: Colour of the overlay; None for the default.
        pattern: How the overlay is filled; None for the default.
        icon: Name of an icon of the studio's set (see `TokenLook.icon`).
    """

    colour: Colour | None = None
    pattern: Literal["plain", "hatch", "dots", "grid"] | None = None
    icon: str | None = None


class PresentationFile(_Look):
    """The contents of `presentation.json`.

    Attributes:
        format: Version of the file format; always 1.
        units: Looks of the unit models, by unit model id.
        scenario_units: Looks of the units of each scenario, by scenario id and
            then scenario unit id; they take the place of the model's look.
        statuses: Looks of the statuses, by status id.
        elements: Looks of the elements, by element id.
        zones: Looks of the zones, by zone id.
    """

    format: Literal[1]
    units: dict[Id, TokenLook] = Field(default_factory=dict)
    scenario_units: dict[Id, dict[Id, TokenLook]] = Field(default_factory=dict)
    statuses: dict[Id, BadgeLook] = Field(default_factory=dict)
    elements: dict[Id, BadgeLook] = Field(default_factory=dict)
    zones: dict[Id, ZoneLook] = Field(default_factory=dict)


_SIMPLE_MAPS: dict[str, type[_Look]] = {
    "units": TokenLook,
    "statuses": BadgeLook,
    "elements": BadgeLook,
    "zones": ZoneLook,
}
"""The maps of the file whose values are looks, with the model of each value."""


def _at(path: str, name: str) -> str:
    """Joins the path of an entry and the name of something inside it."""
    return f"{path}.{name}" if path and name else path or name


def _read_look[T: _Look](
    model: type[T], value: Any, path: str
) -> tuple[T | None, list[tuple[str, str]]]:
    """Validates one look on its own.

    Args:
        model: The kind of look expected.
        value: The entry as the file has it.
        path: Where the entry is in the file, to put before the field of each
            problem.

    Returns:
        The look, None if it does not validate, and the problems found as
        `(field, message)`.
    """
    try:
        return model.model_validate(value), []
    except ValidationError as error:
        return None, [
            (_at(path, field), reason) for field, reason in validation_problems(error)
        ]


def _check_key(key: str, path: str) -> list[tuple[str, str]]:
    """Reports a key that is not an id."""
    if re.fullmatch(ID_PATTERN, key):
        return []
    return [(path, "not an id: use lowercase letters, digits and underscores")]


def _read_map[T: _Look](
    model: type[T], value: Any, path: str
) -> tuple[dict[str, T], list[tuple[str, str]]]:
    """Reads a map of ids to looks, entry by entry."""
    if not isinstance(value, dict):
        return {}, [(path, "expected an object")]
    kept: dict[str, T] = {}
    problems: list[tuple[str, str]] = []
    for key, entry in value.items():
        where = _at(path, key)
        wrong_key = _check_key(key, where)
        look, wrong = _read_look(model, entry, where)
        problems += wrong_key + wrong
        if look is not None and not wrong_key:
            kept[key] = look
    return kept, problems


def read_presentation(data: Any) -> tuple[PresentationFile, list[tuple[str, str]]]:
    """Reads the data of a presentation file, entry by entry.

    Args:
        data: The file as `json.loads` gives it.

    Returns:
        What could be read, and the problems as `(field, message)` in the order
        found. Each entry of each map is validated alone: an entry that does not
        validate, or whose key is not an id, is left out and reported with its
        path (`statuses.burn.colour`); a key that the format does not define is
        reported and ignored. A `format` other than 1 is reported but the
        entries are still read. Data that is not an object gives an empty
        presentation.
    """
    if not isinstance(data, dict):
        return PresentationFile(format=1), [("", "expected a JSON object")]
    problems: list[tuple[str, str]] = []
    if type(data.get("format")) is not int or data["format"] != 1:
        problems.append(("format", "must be 1"))
    maps: dict[str, dict[str, Any]] = {}
    for name, model in _SIMPLE_MAPS.items():
        maps[name], wrong = _read_map(model, data.get(name, {}), name)
        problems += wrong
    scenarios = data.get("scenario_units", {})
    maps["scenario_units"] = {}
    if not isinstance(scenarios, dict):
        problems.append(("scenario_units", "expected an object"))
        scenarios = {}
    for scenario, units in scenarios.items():
        where = _at("scenario_units", scenario)
        wrong = _check_key(scenario, where)
        looks, found = _read_map(TokenLook, units, where)
        problems += wrong + found
        if not wrong and isinstance(units, dict):
            maps["scenario_units"][scenario] = looks
    known = {"format", "scenario_units", *_SIMPLE_MAPS}
    problems += [(key, "unknown key, ignored") for key in data if key not in known]
    return PresentationFile(format=1, **maps), problems


def load_presentation(
    folder: Path,
) -> tuple[str, PresentationFile, list[tuple[str, str]]]:
    """Reads the presentation of a project from its file.

    Args:
        folder: Absolute path of the project folder.

    Returns:
        The hash of the file as it is on disk (`content_hash`; that of an empty
        text when there is no file), what could be read from it (see
        `read_presentation`) and the problems as `(field, message)`. A missing
        file is an empty presentation without problems; a file that cannot be
        read, or is not valid JSON, is an empty presentation with one problem
        about the file as a whole.
    """
    try:
        text, data = read_json_file(folder / PRESENTATION_FILE)
    except FileNotFoundError:
        return content_hash(""), PresentationFile(format=1), []
    except OSError as error:
        reason = f"cannot be read: {error.strerror or error}"
        return content_hash(""), PresentationFile(format=1), [("", reason)]
    if data is None:
        return (
            content_hash(text),
            PresentationFile(format=1),
            [("", "is not valid JSON")],
        )
    presentation, problems = read_presentation(data)
    return content_hash(text), presentation, problems


def format_presentation(data: object) -> str:
    """Writes the data of a presentation as the text of its file.

    Data that validates is written from its model: keys in the order of the
    fields, empty maps and unset values left out, so the same presentation is
    always the same text. Other data is written as given, so that half-edited
    work can be saved. The layout is that of the content files.

    Args:
        data: The presentation, as the client holds it.

    Returns:
        The text of the file, ending with a newline.

    Raises:
        ValueError: If a number in the data is `NaN` or infinite, which is not
            JSON (`not JSON: ...`).
    """
    try:
        value = PresentationFile.model_validate(data).model_dump(
            mode="json", exclude_defaults=True
        )
    except ValidationError:
        value = data
    return format_json(value)


def rename_look(data: Any, kind: str, old_id: str, new_id: str) -> Any | None:
    """Moves the look of a content to its new id.

    The look keeps its place among the entries. A look already under the new id
    (left by a content that was deleted) is replaced: the renamed content brings
    its own.

    Args:
        data: The presentation file as `json.loads` gives it.
        kind: Kind of the renamed content.
        old_id: Its id before.
        new_id: Its id after.

    Returns:
        The data with the look moved; None when the file has no look for the
        content, or is not made as expected.
    """
    name = LOOK_MAPS.get(kind)
    looks = data.get(name) if isinstance(data, dict) and name else None
    if not isinstance(looks, dict) or old_id not in looks:
        return None
    moved = {
        (new_id if key == old_id else key): value
        for key, value in looks.items()
        if key == old_id or key != new_id
    }
    return data | {name: moved}
