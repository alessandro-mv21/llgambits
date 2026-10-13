"""Reading and writing skill definitions as JSON files, one file per skill.

The format is described in docs/skills.md (schema 1). The pydantic models below
describe the files; they are converted to and from the engine's definitions,
which know nothing about files. Each polymorphic object has a "type" field
whose values are stable names of the format.
"""

import json
from collections.abc import Collection, Iterable
from pathlib import Path
from typing import Annotated, Any, Literal, Self, assert_never

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.content.files import (
    CONTENT_ROOT,
    ID_PATTERN,
    USER_ROOT,
    ContentFileError,
    check_id_matches_file,
    load_catalog,
    load_catalog_or_raise,
    read_text,
    validation_error,
    write_text,
)
from src.sim.elements import Element
from src.sim.skills import (
    ApplyStatusDef,
    Area,
    AreaShape,
    CellEffectDef,
    CellsInArea,
    CreateZoneDef,
    DamageDef,
    EffectDef,
    GainAPDef,
    HealDef,
    LoseHpDef,
    MaxHpDamageDef,
    Recipients,
    Relation,
    RemoveStatusDef,
    SkillDef,
    SkillEffect,
    SkillUser,
    UnitsInArea,
)

SCHEMA_VERSION = 1
"""Version of the skill file format written and accepted by this module."""

CONTENT_SKILLS_DIR = CONTENT_ROOT / "skills"
"""Curated skills of the project, under version control."""

USER_SKILLS_DIR = USER_ROOT / "skills"
"""Skills created or modified by the editor, not under version control."""


class _FileModel(BaseModel):
    """Base of the file models: unknown fields and type conversions are errors.

    Strict mode rejects, for instance, true or "3" where an integer is expected.
    """

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


SideName = Literal["self", "ally", "enemy"]
"""Name of one Relation member in the format."""

SIDE_NAMES: dict[Relation, SideName] = {
    Relation.SELF: "self",
    Relation.ALLY: "ally",
    Relation.ENEMY: "enemy",
}
"""Format name of each Relation member, in the order files list them."""


class AreaFile(_FileModel):
    """The "area" object of a skill; see Area.

    radius may be absent, and then is 0, as a point area needs.
    """

    shape: AreaShape
    radius: int = 0

    def to_def(self) -> Area:
        """Build the engine's area.

        Raises:
            ValueError: If the radius does not suit the shape.
        """
        return Area(shape=self.shape, radius=self.radius)

    @classmethod
    def from_def(cls, area: Area) -> Self:
        """Describe an engine area."""
        return cls(shape=area.shape, radius=area.radius)


class UnitsFile(_FileModel):
    """An "on" object of type "units"; see UnitsInArea.

    side lists the relations selected, each at most once; in the engine they
    are combined into one Relation. requires_alive may be absent, and then is
    true.
    """

    type: Literal["units"] = "units"
    side: list[SideName] = Field(min_length=1)
    requires_alive: bool = True

    def to_def(self) -> UnitsInArea:
        """Build the engine's recipients.

        Raises:
            ValueError: If side repeats a relation.
        """
        if len(set(self.side)) != len(self.side):
            raise ValueError("side repeats a relation")
        side = Relation(0)
        for member, name in SIDE_NAMES.items():
            if name in self.side:
                side |= member
        return UnitsInArea(side=side, requires_alive=self.requires_alive)


class UserFile(_FileModel):
    """An "on" object of type "user"; see SkillUser."""

    type: Literal["user"] = "user"

    def to_def(self) -> SkillUser:
        """Build the engine's recipients."""
        return SkillUser()


class CellsFile(_FileModel):
    """An "on" object of type "cells"; see CellsInArea."""

    type: Literal["cells"] = "cells"

    def to_def(self) -> CellsInArea:
        """Build the engine's recipients."""
        return CellsInArea()


OnFile = Annotated[UnitsFile | UserFile | CellsFile, Field(discriminator="type")]
"""Any "on" object; its "type" field selects the model."""


def on_file(on: Recipients) -> UnitsFile | UserFile | CellsFile:
    """Describe the recipients of a skill effect; side follows SIDE_NAMES."""
    match on:
        case UnitsInArea(side=side, requires_alive=requires_alive):
            names: list[SideName] = [
                name for member, name in SIDE_NAMES.items() if member in side
            ]
            return UnitsFile(side=names, requires_alive=requires_alive)
        case SkillUser():
            return UserFile()
        case CellsInArea():
            return CellsFile()
        case _:
            assert_never(on)


class DamageFile(_FileModel):
    """An effect object of type "damage"; see DamageDef.

    element may be absent, and then is physical.
    """

    type: Literal["damage"] = "damage"
    power: int
    element: Element = Element.PHYSICAL

    def to_def(self) -> DamageDef:
        """Build the engine's effect definition.

        Raises:
            ValueError: If the values are rejected by DamageDef.
        """
        return DamageDef(power=self.power, element=self.element)


class MaxHpDamageFile(_FileModel):
    """An effect object of type "max_hp_damage"; see MaxHpDamageDef.

    element may be absent, and then is physical.
    """

    type: Literal["max_hp_damage"] = "max_hp_damage"
    max_hp_percent: int
    element: Element = Element.PHYSICAL

    def to_def(self) -> MaxHpDamageDef:
        """Build the engine's effect definition.

        Raises:
            ValueError: If the values are rejected by MaxHpDamageDef.
        """
        return MaxHpDamageDef(
            max_hp_percent=self.max_hp_percent,
            element=self.element,
        )


class HealFile(_FileModel):
    """An effect object of type "heal"; see HealDef."""

    type: Literal["heal"] = "heal"
    max_hp_percent: int

    def to_def(self) -> HealDef:
        """Build the engine's effect definition.

        Raises:
            ValueError: If the values are rejected by HealDef.
        """
        return HealDef(max_hp_percent=self.max_hp_percent)


class LoseHpFile(_FileModel):
    """An effect object of type "lose_hp"; see LoseHpDef."""

    type: Literal["lose_hp"] = "lose_hp"
    max_hp_percent: int

    def to_def(self) -> LoseHpDef:
        """Build the engine's effect definition.

        Raises:
            ValueError: If the values are rejected by LoseHpDef.
        """
        return LoseHpDef(max_hp_percent=self.max_hp_percent)


class ApplyStatusFile(_FileModel):
    """An effect object of type "apply_status"; see ApplyStatusDef.

    The status must exist in the status catalog; the catalogs check it, not
    this model. turns is required: null for a status without a turn limit.
    """

    type: Literal["apply_status"] = "apply_status"
    status_id: str = Field(pattern=ID_PATTERN)
    turns: int | None

    def to_def(self) -> ApplyStatusDef:
        """Build the engine's effect definition.

        Raises:
            ValueError: If the values are rejected by ApplyStatusDef.
        """
        return ApplyStatusDef(status_id=self.status_id, turns=self.turns)


class RemoveStatusFile(_FileModel):
    """An effect object of type "remove_status"; see RemoveStatusDef.

    The status must exist in the status catalog; the catalogs check it, not
    this model.
    """

    type: Literal["remove_status"] = "remove_status"
    status_id: str = Field(pattern=ID_PATTERN)

    def to_def(self) -> RemoveStatusDef:
        """Build the engine's effect definition."""
        return RemoveStatusDef(status_id=self.status_id)


class CreateZoneFile(_FileModel):
    """An effect object of type "create_zone"; see CreateZoneDef.

    Only skills may have it; the zone must exist in the zone catalog, which
    the catalogs check, not this model. turns is required: null for a zone
    without a turn limit.
    """

    type: Literal["create_zone"] = "create_zone"
    zone_id: str = Field(pattern=ID_PATTERN)
    turns: int | None

    def to_def(self) -> CreateZoneDef:
        """Build the engine's effect definition.

        Raises:
            ValueError: If the values are rejected by CreateZoneDef.
        """
        return CreateZoneDef(zone_id=self.zone_id, turns=self.turns)


class GainAPFile(_FileModel):
    """An effect object of type "gain_ap"; see GainAPDef."""

    type: Literal["gain_ap"] = "gain_ap"
    amount: int

    def to_def(self) -> GainAPDef:
        """Build the engine's effect definition.

        Raises:
            ValueError: If the values are rejected by GainAPDef.
        """
        return GainAPDef(amount=self.amount)


AnyEffectFile = (
    DamageFile
    | MaxHpDamageFile
    | HealFile
    | LoseHpFile
    | ApplyStatusFile
    | RemoveStatusFile
    | GainAPFile
    | CreateZoneFile
)
"""Every effect model of the format."""

EffectFile = Annotated[AnyEffectFile, Field(discriminator="type")]
"""Any effect object; its "type" field selects the model. Also used by the
periodic effects of status files."""


def effect_file(effect: EffectDef) -> AnyEffectFile:
    """Describe an engine effect definition.

    Raises:
        TypeError: If the effect type has no representation in the format.
    """
    match effect:
        case DamageDef(power=power, element=element):
            return DamageFile(power=power, element=element)
        case MaxHpDamageDef(max_hp_percent=percent, element=element):
            return MaxHpDamageFile(max_hp_percent=percent, element=element)
        case HealDef(max_hp_percent=percent):
            return HealFile(max_hp_percent=percent)
        case LoseHpDef(max_hp_percent=percent):
            return LoseHpFile(max_hp_percent=percent)
        case ApplyStatusDef(status_id=status_id, turns=turns):
            return ApplyStatusFile(status_id=status_id, turns=turns)
        case RemoveStatusDef(status_id=status_id):
            return RemoveStatusFile(status_id=status_id)
        case GainAPDef(amount=amount):
            return GainAPFile(amount=amount)
        case CreateZoneDef(zone_id=zone_id, turns=turns):
            return CreateZoneFile(zone_id=zone_id, turns=turns)
        case _:
            raise TypeError(f"Unsupported effect definition: {type(effect).__name__}")


class SkillEffectFile(_FileModel):
    """An object of the "effects" list of a skill; see SkillEffect."""

    on: OnFile
    effect: EffectFile


class SkillFile(_FileModel):
    """The content of a skill file; see SkillDef.

    area may be absent, and then the skill covers only the aimed cell;
    cost_ap may be absent, and then is 0.
    """

    schema_version: Literal[1] = Field(alias="schema")
    id: str = Field(pattern=ID_PATTERN)
    name: str = Field(min_length=1)
    description: str = ""
    max_distance: int = Field(ge=0)
    area: AreaFile = AreaFile(shape=AreaShape.POINT)
    effects: list[SkillEffectFile] = Field(min_length=1)
    cost_ap: int = Field(default=0, ge=0)

    @classmethod
    def from_def(cls, skill: SkillDef) -> Self:
        """Describe an engine skill definition, with every field.

        Raises:
            ValidationError: If the skill's id is not allowed in the format.
            TypeError: If an effect has no representation in the format.
        """
        return cls(
            schema=SCHEMA_VERSION,
            id=skill.id,
            name=skill.name,
            description=skill.description,
            max_distance=skill.max_distance,
            area=AreaFile.from_def(skill.area),
            effects=[
                SkillEffectFile(
                    on=on_file(effect.on), effect=effect_file(effect.effect)
                )
                for effect in skill.effects
            ],
            cost_ap=skill.cost_ap,
        )


SKILL_TAGGED = ("on", "effect")
"""Fields of skill files whose objects have a "type": pydantic adds the type
to error locations."""

STATUS_TAGGED = ("periodic", "condition")
"""Fields and lists of status files whose objects have a "type"; see
SKILL_TAGGED."""


def load_skill(path: Path) -> SkillDef:
    """Read a skill definition from a file.

    Args:
        path: A .json file in the skill format; its name without extension
            must be the skill's id.

    Returns:
        The skill definition.

    Raises:
        ContentFileError: If the file cannot be read or does not follow the
            format; the message gives the file, the field and the reason.
    """
    return _skill_from_text(read_text(path), path)


def skill_from_data(data: Any, path: Path) -> SkillDef:
    """Build a skill definition from decoded file content, such as an editor draft.

    The checks and messages are the same as for a file read from disk.

    Args:
        data: JSON-compatible content in the skill format.
        path: The file the content is meant for; its name must match the id.

    Returns:
        The skill definition.

    Raises:
        ContentFileError: If the content does not follow the format.
    """
    return _skill_from_text(json.dumps(data), path)


def _skill_from_text(text: str, path: Path) -> SkillDef:
    """Parse and check the text of a skill file; see load_skill."""
    try:
        file = SkillFile.model_validate_json(text)
    except ValidationError as error:
        raise validation_error(path, error, SKILL_TAGGED) from error
    check_id_matches_file(path, file.id)

    try:
        area = file.area.to_def()
    except ValueError as error:
        raise ContentFileError(path, "area", str(error)) from error
    effects = []
    for index, item in enumerate(file.effects):
        field = f"effects[{index}]"
        try:
            on = item.on.to_def()
        except ValueError as error:
            raise ContentFileError(path, f"{field}.on", str(error)) from error
        try:
            effect = item.effect.to_def()
        except ValueError as error:
            raise ContentFileError(path, f"{field}.effect", str(error)) from error
        try:
            effects.append(SkillEffect(on=on, effect=effect))
        except ValueError as error:
            raise ContentFileError(path, field, str(error)) from error
    try:
        return SkillDef(
            id=file.id,
            name=file.name,
            description=file.description,
            max_distance=file.max_distance,
            area=area,
            effects=tuple(effects),
            cost_ap=file.cost_ap,
        )
    except ValueError as error:
        raise ContentFileError(path, "effects", str(error)) from error


def unknown_status_error(
    effects: Iterable[EffectDef],
    field: str,
    status_ids: Collection[str],
    path: Path,
    *,
    item_field: str = "",
) -> ContentFileError | None:
    """Find the first effect that applies or removes a status missing from the catalog.

    Args:
        effects: The effects to check, such as a skill's effect_defs or a
            status's periodic effects.
        field: Name of their list in the file, such as "periodic".
        status_ids: IDs of the available statuses.
        path: The file the effects come from.
        item_field: Where the effect object sits in each item of the list:
            ".effect" for a skill, "" when the items are the effects.

    Returns:
        The error at the field of the status ID, or None if every status exists.
    """
    for index, effect in enumerate(effects):
        if (
            isinstance(effect, ApplyStatusDef | RemoveStatusDef)
            and effect.status_id not in status_ids
        ):
            return ContentFileError(
                path,
                f"{field}[{index}]{item_field}.status_id",
                f"unknown status {effect.status_id!r}",
            )
    return None


def unknown_zone_error(
    effects: Iterable[EffectDef], zone_ids: Collection[str], path: Path
) -> ContentFileError | None:
    """Find the first effect of a skill that creates a zone missing from the catalog.

    Args:
        effects: The skill's effect_defs.
        zone_ids: IDs of the available zones.
        path: The file the effects come from.

    Returns:
        The error at the field of the zone ID, or None if every zone exists.
    """
    for index, effect in enumerate(effects):
        if isinstance(effect, CreateZoneDef) and effect.zone_id not in zone_ids:
            return ContentFileError(
                path,
                f"effects[{index}].effect.zone_id",
                f"unknown zone {effect.zone_id!r}",
            )
    return None


def skill_only_error(
    effects: Iterable[EffectDef], field: str, path: Path
) -> ContentFileError | None:
    """Find the first effect in a list that only skills may have.

    Only skills have effects that act on cells.

    Args:
        effects: The effects to check, such as a status's periodic effects.
        field: Name of their list in the file, such as "periodic".
        path: The file the effects come from.

    Returns:
        The error at the effect, or None if every effect is allowed outside
        skills.
    """
    for index, effect in enumerate(effects):
        if isinstance(effect, CellEffectDef):
            return ContentFileError(
                path, f"{field}[{index}]", "only skills can act on cells"
            )
    return None


def skill_to_data(skill: SkillDef) -> dict[str, Any]:
    """Describe a skill definition as file content, with every field.

    Args:
        skill: The skill definition.

    Returns:
        JSON-compatible content in the skill format.

    Raises:
        ValidationError: If the skill's id is not allowed in the format.
    """
    return SkillFile.from_def(skill).model_dump(mode="json", by_alias=True)


def save_skill(skill: SkillDef, directory: Path) -> Path:
    """Write a skill definition to <directory>/<id>.json, replacing any existing file.

    Args:
        skill: The skill definition.
        directory: Where to write the file; created if missing.

    Returns:
        The path of the written file.

    Raises:
        ContentFileError: If the skill cannot be described in the format, for
            instance because its id cannot be used as a file name.
    """
    path = directory / f"{skill.id}.json"
    try:
        file = SkillFile.from_def(skill)
    except ValidationError as error:
        raise validation_error(path, error, SKILL_TAGGED) from error
    write_text(path, file.model_dump_json(by_alias=True, indent=2))
    return path


def load_skill_catalog(
    directories: Iterable[Path],
) -> tuple[list[SkillDef], list[ContentFileError]]:
    """Read every skill file in some directories, collecting errors.

    See files.load_catalog for the order and the handling of duplicate ids.

    Args:
        directories: The directories to read.

    Returns:
        The valid skills and the errors of the other files.
    """
    return load_catalog(directories, load_skill)


def load_skill_catalog_or_raise(directories: Iterable[Path]) -> list[SkillDef]:
    """Read every skill file in some directories, failing on any invalid file.

    Raises:
        ExceptionGroup: With one ContentFileError per invalid file.
    """
    return load_catalog_or_raise(directories, load_skill)
