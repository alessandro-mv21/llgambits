"""Reading and writing skill definitions as JSON files, one file per skill.

The format is described in docs/skills.md (schema 1). The pydantic models below
describe the files; they are converted to and from the engine's definitions,
which know nothing about files. Each polymorphic object has a "type" field
whose values are stable names of the format.
"""

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.sim.skills import (
    DamageDef,
    EffectDef,
    HealDef,
    SkillDef,
    TargetSide,
    UnitTargeting,
)

SCHEMA_VERSION = 1
"""Version of the skill file format written and accepted by this module."""

_ROOT = Path(__file__).resolve().parents[2]

CONTENT_SKILLS_DIR = _ROOT / "content" / "skills"
"""Curated skills of the project, under version control."""

USER_SKILLS_DIR = _ROOT / "user" / "skills"
"""Skills created or modified by the editor, not under version control."""

ID_PATTERN = r"^[a-z0-9_]+$"
"""Allowed skill IDs; an ID is also the name of the skill's file."""


class _FileModel(BaseModel):
    """Base of the file models: unknown fields and type conversions are errors.

    Strict mode rejects, for instance, true or "3" where an integer is expected.
    """

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class UnitTargetingFile(_FileModel):
    """A targeting object of type "unit"; see UnitTargeting."""

    type: Literal["unit"] = "unit"
    side: TargetSide
    max_distance: int
    requires_alive: bool = True

    def to_def(self) -> UnitTargeting:
        """Build the engine's targeting rule.

        Raises:
            ValueError: If the values are rejected by UnitTargeting.
        """
        return UnitTargeting(
            side=self.side,
            max_distance=self.max_distance,
            requires_alive=self.requires_alive,
        )

    @classmethod
    def from_def(cls, targeting: UnitTargeting) -> Self:
        """Describe an engine targeting rule."""
        return cls(
            side=targeting.side,
            max_distance=targeting.max_distance,
            requires_alive=targeting.requires_alive,
        )


class DamageFile(_FileModel):
    """An effect object of type "damage"; see DamageDef."""

    type: Literal["damage"] = "damage"
    amount: int

    def to_def(self) -> DamageDef:
        """Build the engine's effect definition.

        Raises:
            ValueError: If the values are rejected by DamageDef.
        """
        return DamageDef(amount=self.amount)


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


EffectFile = Annotated[DamageFile | HealFile, Field(discriminator="type")]
"""Any effect object; its "type" field selects the model."""


def _effect_file(effect: EffectDef) -> DamageFile | HealFile:
    """Describe an engine effect definition.

    Raises:
        TypeError: If the effect type has no representation in the format.
    """
    match effect:
        case DamageDef(amount=amount):
            return DamageFile(amount=amount)
        case HealDef(max_hp_percent=percent):
            return HealFile(max_hp_percent=percent)
        case _:
            raise TypeError(f"Unsupported effect definition: {type(effect).__name__}")


class SkillFile(_FileModel):
    """The content of a skill file; see SkillDef."""

    schema_version: Literal[1] = Field(alias="schema")
    id: str = Field(pattern=ID_PATTERN)
    name: str = Field(min_length=1)
    targeting: UnitTargetingFile
    effects: list[EffectFile] = Field(min_length=1)

    @classmethod
    def from_def(cls, skill: SkillDef) -> Self:
        """Describe an engine skill definition, with every field.

        Raises:
            ValidationError: If the skill's id is not allowed in the format.
        """
        return cls(
            schema=SCHEMA_VERSION,
            id=skill.id,
            name=skill.name,
            targeting=UnitTargetingFile.from_def(skill.targeting),
            effects=[_effect_file(effect) for effect in skill.effects],
        )


class SkillFileError(ValueError):
    """A skill file cannot be read, or a skill cannot be written.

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


_TAGGED_LISTS = ("effects",)
"""Lists of objects with a "type": pydantic adds the type to error locations."""


def _field_path(loc: tuple[str | int, ...]) -> str:
    """Turn a pydantic error location into a field path of the file.

    ("effects", 0, "heal", "max_hp_percent") becomes "effects[0].max_hp_percent":
    the "type" that pydantic inserts after an index of a tagged list is left out.
    """
    path = ""
    for index, part in enumerate(loc):
        if isinstance(part, int):
            path += f"[{part}]"
        elif (
            index >= 2
            and loc[index - 2] in _TAGGED_LISTS
            and isinstance(loc[index - 1], int)
        ):
            continue
        else:
            path += f".{part}" if path else part
    return path


def _validation_error(path: Path, error: ValidationError) -> SkillFileError:
    """Describe the first problem found by pydantic, with the value found."""
    first = error.errors()[0]
    reason = first["msg"]
    value = first.get("input")
    # The input is the parent object for a missing field, the whole text for
    # invalid JSON: only single values are shown
    if first["type"] not in ("missing", "json_invalid") and not isinstance(
        value, dict | list
    ):
        reason += f", found {json.dumps(value, ensure_ascii=False)}"
    return SkillFileError(path, _field_path(first["loc"]), reason)


def load_skill(path: Path) -> SkillDef:
    """Read a skill definition from a file.

    Args:
        path: A .json file in the skill format; its name without extension
            must be the skill's id.

    Returns:
        The skill definition.

    Raises:
        SkillFileError: If the file cannot be read or does not follow the
            format; the message gives the file, the field and the reason.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise SkillFileError(path, "", f"cannot be read: {error.strerror}") from error
    return _skill_from_text(text, path)


def skill_from_data(data: Any, path: Path) -> SkillDef:
    """Build a skill definition from decoded file content, such as an editor draft.

    The checks and messages are the same as for a file read from disk.

    Args:
        data: JSON-compatible content in the skill format.
        path: The file the content is meant for; its name must match the id.

    Returns:
        The skill definition.

    Raises:
        SkillFileError: If the content does not follow the format.
    """
    return _skill_from_text(json.dumps(data), path)


def _skill_from_text(text: str, path: Path) -> SkillDef:
    """Parse and check the text of a skill file; see load_skill."""
    try:
        file = SkillFile.model_validate_json(text)
    except ValidationError as error:
        raise _validation_error(path, error) from error
    if file.id != path.stem:
        raise SkillFileError(path, "id", f"must match the file name {path.stem!r}")

    try:
        targeting = file.targeting.to_def()
    except ValueError as error:
        raise SkillFileError(path, "targeting", str(error)) from error
    effects = []
    for index, effect in enumerate(file.effects):
        try:
            effects.append(effect.to_def())
        except ValueError as error:
            raise SkillFileError(path, f"effects[{index}]", str(error)) from error
    return SkillDef(
        id=file.id, name=file.name, targeting=targeting, effects=tuple(effects)
    )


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
        SkillFileError: If the skill cannot be described in the format, for
            instance because its id cannot be used as a file name.
    """
    path = directory / f"{skill.id}.json"
    try:
        file = SkillFile.from_def(skill)
    except ValidationError as error:
        raise _validation_error(path, error) from error
    directory.mkdir(parents=True, exist_ok=True)
    text = file.model_dump_json(by_alias=True, indent=2)
    path.write_text(text + "\n", encoding="utf-8")
    return path


def load_catalog(
    directories: Iterable[Path],
) -> tuple[list[SkillDef], list[SkillFileError]]:
    """Read every skill file in some directories, collecting errors.

    Files are read in directory order, then by name; missing directories and
    files without the .json extension are skipped. When several files define
    the same id, each of them is reported and none is loaded.

    Args:
        directories: The directories to read.

    Returns:
        The valid skills and the errors of the other files.
    """
    loaded: list[tuple[Path, SkillDef]] = []
    errors: list[SkillFileError] = []
    for directory in directories:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.json")):
            try:
                loaded.append((path, load_skill(path)))
            except SkillFileError as error:
                errors.append(error)

    paths_by_id: dict[str, list[Path]] = {}
    for path, skill in loaded:
        paths_by_id.setdefault(skill.id, []).append(path)
    skills = []
    for path, skill in loaded:
        paths = paths_by_id[skill.id]
        if len(paths) == 1:
            skills.append(skill)
            continue
        others = ", ".join(str(other) for other in paths if other != path)
        errors.append(SkillFileError(path, "id", f"also defined in {others}"))
    return skills, errors


def load_catalog_or_raise(directories: Iterable[Path]) -> list[SkillDef]:
    """Read every skill file in some directories, failing on any invalid file.

    Args:
        directories: The directories to read.

    Returns:
        The skills, when every file is valid.

    Raises:
        ExceptionGroup: With one SkillFileError per invalid file.
    """
    skills, errors = load_catalog(directories)
    if errors:
        raise ExceptionGroup("invalid skill files", errors)
    return skills
