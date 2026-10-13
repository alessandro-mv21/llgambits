"""Reading and writing status definitions as JSON files, one file per status.

The format is described in docs/statuses.md (schema 1). Periodic effects use
the effect objects of the skill format.
"""

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Any, Literal, Self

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
from src.content.skill_files import (
    STATUS_TAGGED,
    EffectFile,
    effect_file,
    skill_only_error,
)
from src.sim.conditions import Condition, HasStatus, HpBelow, SkillIs, Subject
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.statuses import StatusDef, Trigger

SCHEMA_VERSION = 1
"""Version of the status file format written and accepted by this module."""

CONTENT_STATUSES_DIR = CONTENT_ROOT / "statuses"
"""Curated statuses of the project, under version control."""

USER_STATUSES_DIR = USER_ROOT / "statuses"
"""Statuses created or modified by the editor, not under version control."""


class _FileModel(BaseModel):
    """Base of the file models: unknown fields and type conversions are errors."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class HpBelowFile(_FileModel):
    """A "condition" object of type "hp_below"; see HpBelow."""

    type: Literal["hp_below"]
    subject: Subject
    percent: int

    def to_def(self) -> HpBelow:
        """Build the engine's condition.

        Raises:
            ValueError: If the values are rejected by HpBelow.
        """
        return HpBelow(subject=self.subject, percent=self.percent)


class HasStatusFile(_FileModel):
    """A "condition" object of type "has_status"; see HasStatus."""

    type: Literal["has_status"]
    subject: Subject
    status_id: str = Field(pattern=ID_PATTERN)

    def to_def(self) -> HasStatus:
        """Build the engine's condition."""
        return HasStatus(subject=self.subject, status_id=self.status_id)


class SkillIsFile(_FileModel):
    """A "condition" object of type "skill_is"; see SkillIs."""

    type: Literal["skill_is"]
    skill_id: str = Field(pattern=ID_PATTERN)

    def to_def(self) -> SkillIs:
        """Build the engine's condition."""
        return SkillIs(skill_id=self.skill_id)


ConditionFile = Annotated[
    HpBelowFile | HasStatusFile | SkillIsFile, Field(discriminator="type")
]
"""Any "condition" object, told apart by its "type"."""


def condition_file(condition: Condition) -> HpBelowFile | HasStatusFile | SkillIsFile:
    """Describe an engine condition as a "condition" object.

    Raises:
        TypeError: If the condition has no representation in the format.
    """
    match condition:
        case HpBelow(subject=subject, percent=percent):
            return HpBelowFile(type="hp_below", subject=subject, percent=percent)
        case HasStatus(subject=subject, status_id=status_id):
            return HasStatusFile(
                type="has_status", subject=subject, status_id=status_id
            )
        case SkillIs(skill_id=skill_id):
            return SkillIsFile(type="skill_is", skill_id=skill_id)
        case _:
            raise TypeError(f"Unsupported condition: {type(condition).__name__}")


class ModifierFile(_FileModel):
    """An object of the "modifiers" list; see StatModifier.

    condition may be absent, and then the modifier is always active.
    """

    stat: Stat
    op: ModifierOp
    value: int
    condition: ConditionFile | None = None

    @classmethod
    def from_def(cls, modifier: StatModifier) -> Self:
        """Describe an engine modifier, with every field."""
        return cls(
            stat=modifier.stat,
            op=modifier.op,
            value=modifier.value,
            condition=(
                None
                if modifier.condition is None
                else condition_file(modifier.condition)
            ),
        )

    def to_def(self) -> StatModifier:
        """Build the engine's modifier.

        Raises:
            ValueError: If the values are rejected by StatModifier or by the
                condition.
        """
        return StatModifier(
            stat=self.stat,
            op=self.op,
            value=self.value,
            condition=None if self.condition is None else self.condition.to_def(),
        )


class StatusFile(_FileModel):
    """The content of a status file; see StatusDef."""

    schema_version: Literal[1] = Field(alias="schema")
    id: str = Field(pattern=ID_PATTERN)
    name: str = Field(min_length=1)
    description: str = ""
    modifiers: list[ModifierFile] = []
    periodic: list[EffectFile] = []
    consumed_by: Trigger | None = None

    @classmethod
    def from_def(cls, status: StatusDef) -> Self:
        """Describe an engine status definition, with every field.

        Raises:
            ValidationError: If the status's id is not allowed in the format.
            TypeError: If a periodic effect has no representation in the format.
        """
        return cls(
            schema=SCHEMA_VERSION,
            id=status.id,
            name=status.name,
            description=status.description,
            modifiers=[ModifierFile.from_def(m) for m in status.modifiers],
            periodic=[effect_file(effect) for effect in status.periodic],
            consumed_by=status.consumed_by,
        )


def load_status(path: Path) -> StatusDef:
    """Read a status definition from a file.

    Args:
        path: A .json file in the status format; its name without extension
            must be the status's id.

    Returns:
        The status definition.

    Raises:
        ContentFileError: If the file cannot be read or does not follow the
            format; the message gives the file, the field and the reason.
    """
    return _status_from_text(read_text(path), path)


def status_from_data(data: Any, path: Path) -> StatusDef:
    """Build a status definition from decoded file content, such as a draft.

    Args:
        data: JSON-compatible content in the status format.
        path: The file the content is meant for; its name must match the id.

    Returns:
        The status definition.

    Raises:
        ContentFileError: If the content does not follow the format.
    """
    return _status_from_text(json.dumps(data), path)


def _status_from_text(text: str, path: Path) -> StatusDef:
    """Parse and check the text of a status file; see load_status."""
    try:
        file = StatusFile.model_validate_json(text)
    except ValidationError as error:
        raise validation_error(path, error, STATUS_TAGGED) from error
    check_id_matches_file(path, file.id)

    modifiers = []
    for index, modifier in enumerate(file.modifiers):
        try:
            modifiers.append(modifier.to_def())
        except ValueError as error:
            raise ContentFileError(path, f"modifiers[{index}]", str(error)) from error
    periodic = []
    for index, effect in enumerate(file.periodic):
        try:
            periodic.append(effect.to_def())
        except ValueError as error:
            raise ContentFileError(path, f"periodic[{index}]", str(error)) from error
    if error := skill_only_error(periodic, "periodic", path):
        raise error
    return StatusDef(
        id=file.id,
        name=file.name,
        description=file.description,
        modifiers=tuple(modifiers),
        periodic=tuple(periodic),
        consumed_by=file.consumed_by,
    )


def status_to_data(status: StatusDef) -> dict[str, Any]:
    """Describe a status definition as file content, with every field.

    Args:
        status: The status definition.

    Returns:
        JSON-compatible content in the status format.
    """
    return StatusFile.from_def(status).model_dump(mode="json", by_alias=True)


def save_status(status: StatusDef, directory: Path) -> Path:
    """Write a status definition to <directory>/<id>.json, replacing any file.

    Args:
        status: The status definition.
        directory: Where to write the file; created if missing.

    Returns:
        The path of the written file.

    Raises:
        ContentFileError: If the status cannot be described in the format.
    """
    path = directory / f"{status.id}.json"
    try:
        file = StatusFile.from_def(status)
    except ValidationError as error:
        raise validation_error(path, error, STATUS_TAGGED) from error
    write_text(path, file.model_dump_json(by_alias=True, indent=2))
    return path


def load_status_catalog(
    directories: Iterable[Path],
) -> tuple[list[StatusDef], list[ContentFileError]]:
    """Read every status file in some directories, collecting errors.

    See files.load_catalog for the order and the handling of duplicate ids.
    """
    return load_catalog(directories, load_status)


def load_status_catalog_or_raise(directories: Iterable[Path]) -> list[StatusDef]:
    """Read every status file in some directories, failing on any invalid file.

    Raises:
        ExceptionGroup: With one ContentFileError per invalid file.
    """
    return load_catalog_or_raise(directories, load_status)
