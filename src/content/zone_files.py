"""Reading and writing zone definitions as JSON files, one file per zone.

The format is described in docs/zones.md (schema 1). The effects use the
effect objects of the skill format.
"""

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.content.files import (
    CONTENT_ROOT,
    ID_PATTERN,
    USER_ROOT,
    ContentFileError,
    check_id_matches_file,
    load_catalog,
    read_text,
    validation_error,
    write_text,
)
from src.content.skill_files import (
    TAGGED_LISTS,
    EffectFile,
    cell_effect_error,
    effect_file,
)
from src.sim.skills import EffectDef
from src.sim.zones import ZoneDef

SCHEMA_VERSION = 1
"""Version of the zone file format written and accepted by this module."""

CONTENT_ZONES_DIR = CONTENT_ROOT / "zones"
"""Curated zones of the project, under version control."""

USER_ZONES_DIR = USER_ROOT / "zones"
"""Zones created or modified by the editor, not under version control."""

ZONE_TAGGED_LISTS = (*TAGGED_LISTS, "on_enter", "on_stay")
"""Lists whose items have a "type" field, for the error locations."""


class _FileModel(BaseModel):
    """Base of the file models: unknown fields and type conversions are errors."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class ZoneFile(_FileModel):
    """The content of a zone file; see ZoneDef.

    on_enter and on_stay may be absent, and then are empty; turns may be
    absent, and then the zone lasts until the battle ends; move_cost may be
    absent, and then is 1.
    """

    schema_version: Literal[1] = Field(alias="schema")
    id: str = Field(pattern=ID_PATTERN)
    name: str = Field(min_length=1)
    description: str = ""
    on_enter: list[EffectFile] = []
    on_stay: list[EffectFile] = []
    turns: int | None = None
    move_cost: int = 1

    @classmethod
    def from_def(cls, zone: ZoneDef) -> Self:
        """Describe an engine zone definition, with every field.

        Raises:
            ValidationError: If the zone's id is not allowed in the format.
            TypeError: If an effect has no representation in the format.
        """
        return cls(
            schema=SCHEMA_VERSION,
            id=zone.id,
            name=zone.name,
            description=zone.description,
            on_enter=[effect_file(effect) for effect in zone.on_enter],
            on_stay=[effect_file(effect) for effect in zone.on_stay],
            turns=zone.turns,
            move_cost=zone.move_cost,
        )


def load_zone(path: Path) -> ZoneDef:
    """Read a zone definition from a file.

    Args:
        path: A .json file in the zone format; its name without extension
            must be the zone's id.

    Returns:
        The zone definition.

    Raises:
        ContentFileError: If the file cannot be read or does not follow the
            format; the message gives the file, the field and the reason.
    """
    return _zone_from_text(read_text(path), path)


def zone_from_data(data: Any, path: Path) -> ZoneDef:
    """Build a zone definition from decoded file content, such as a draft.

    Args:
        data: JSON-compatible content in the zone format.
        path: The file the content is meant for; its name must match the id.

    Returns:
        The zone definition.

    Raises:
        ContentFileError: If the content does not follow the format.
    """
    return _zone_from_text(json.dumps(data), path)


def _effects(
    effects: list[EffectFile], field: str, path: Path
) -> tuple[EffectDef, ...]:
    """Build the engine's effects of a list of the file.

    Raises:
        ContentFileError: At the first effect whose values are rejected.
    """
    result = []
    for index, effect in enumerate(effects):
        try:
            result.append(effect.to_def())
        except ValueError as error:
            raise ContentFileError(path, f"{field}[{index}]", str(error)) from error
    return tuple(result)


def _zone_from_text(text: str, path: Path) -> ZoneDef:
    """Parse and check the text of a zone file; see load_zone."""
    try:
        file = ZoneFile.model_validate_json(text)
    except ValidationError as error:
        raise validation_error(path, error, ZONE_TAGGED_LISTS) from error
    check_id_matches_file(path, file.id)
    on_enter = _effects(file.on_enter, "on_enter", path)
    on_stay = _effects(file.on_stay, "on_stay", path)
    for field, effects in (("on_enter", on_enter), ("on_stay", on_stay)):
        if error := cell_effect_error(effects, field, path):
            raise error
    # each limit is checked alone, so the error points at its field
    for field in ("turns", "move_cost"):
        try:
            ZoneDef(id=file.id, name=file.name, **{field: getattr(file, field)})
        except ValueError as error:
            raise ContentFileError(path, field, str(error)) from error
    return ZoneDef(
        id=file.id,
        name=file.name,
        description=file.description,
        on_enter=on_enter,
        on_stay=on_stay,
        turns=file.turns,
        move_cost=file.move_cost,
    )


def zone_to_data(zone: ZoneDef) -> dict[str, Any]:
    """Describe a zone definition as file content, with every field.

    Args:
        zone: The zone definition.

    Returns:
        JSON-compatible content in the zone format.
    """
    return ZoneFile.from_def(zone).model_dump(mode="json", by_alias=True)


def save_zone(zone: ZoneDef, directory: Path) -> Path:
    """Write a zone definition to <directory>/<id>.json, replacing any file.

    Args:
        zone: The zone definition.
        directory: Where to write the file; created if missing.

    Returns:
        The path of the written file.

    Raises:
        ContentFileError: If the zone cannot be described in the format.
    """
    path = directory / f"{zone.id}.json"
    try:
        file = ZoneFile.from_def(zone)
    except ValidationError as error:
        raise validation_error(path, error, ZONE_TAGGED_LISTS) from error
    write_text(path, file.model_dump_json(by_alias=True, indent=2))
    return path


def load_zone_catalog(
    directories: Iterable[Path],
) -> tuple[list[ZoneDef], list[ContentFileError]]:
    """Read every zone file in some directories, collecting errors.

    See files.load_catalog for the order and the handling of duplicate ids.
    """
    return load_catalog(directories, load_zone)
