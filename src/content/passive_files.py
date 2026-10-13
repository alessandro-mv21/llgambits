"""Reading and writing passive definitions as JSON files, one file per passive.

The format is described in docs/passives.md (schema 1). Modifiers use the
modifier objects of the status format.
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
    load_catalog_or_raise,
    read_text,
    validation_error,
    write_text,
)
from src.content.status_files import ModifierFile
from src.sim.passives import PassiveDef

SCHEMA_VERSION = 1
"""Version of the passive file format written and accepted by this module."""

CONTENT_PASSIVES_DIR = CONTENT_ROOT / "passives"
"""Curated passives of the project, under version control."""

USER_PASSIVES_DIR = USER_ROOT / "passives"
"""Passives created or modified by the editor, not under version control."""

PASSIVE_TAGGED = ("condition",)
"""Fields of passive files whose objects have a "type"; see
skill_files.SKILL_TAGGED."""


class _FileModel(BaseModel):
    """Base of the file models: unknown fields and type conversions are errors."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class PassiveFile(_FileModel):
    """The content of a passive file; see PassiveDef."""

    schema_version: Literal[1] = Field(alias="schema")
    id: str = Field(pattern=ID_PATTERN)
    name: str = Field(min_length=1)
    description: str = ""
    modifiers: list[ModifierFile] = []

    @classmethod
    def from_def(cls, passive: PassiveDef) -> Self:
        """Describe an engine passive definition, with every field.

        Raises:
            ValidationError: If the passive's id is not allowed in the format.
        """
        return cls(
            schema=SCHEMA_VERSION,
            id=passive.id,
            name=passive.name,
            description=passive.description,
            modifiers=[ModifierFile.from_def(m) for m in passive.modifiers],
        )


def load_passive(path: Path) -> PassiveDef:
    """Read a passive definition from a file.

    Args:
        path: A .json file in the passive format; its name without extension
            must be the passive's id.

    Returns:
        The passive definition.

    Raises:
        ContentFileError: If the file cannot be read or does not follow the
            format; the message gives the file, the field and the reason.
    """
    return _passive_from_text(read_text(path), path)


def passive_from_data(data: Any, path: Path) -> PassiveDef:
    """Build a passive definition from decoded file content, such as a draft.

    Args:
        data: JSON-compatible content in the passive format.
        path: The file the content is meant for; its name must match the id.

    Returns:
        The passive definition.

    Raises:
        ContentFileError: If the content does not follow the format.
    """
    return _passive_from_text(json.dumps(data), path)


def _passive_from_text(text: str, path: Path) -> PassiveDef:
    """Parse and check the text of a passive file; see load_passive."""
    try:
        file = PassiveFile.model_validate_json(text)
    except ValidationError as error:
        raise validation_error(path, error, PASSIVE_TAGGED) from error
    check_id_matches_file(path, file.id)

    modifiers = []
    for index, modifier in enumerate(file.modifiers):
        try:
            modifiers.append(modifier.to_def())
        except ValueError as error:
            raise ContentFileError(path, f"modifiers[{index}]", str(error)) from error
    return PassiveDef(
        id=file.id,
        name=file.name,
        description=file.description,
        modifiers=tuple(modifiers),
    )


def passive_to_data(passive: PassiveDef) -> dict[str, Any]:
    """Describe a passive definition as file content, with every field.

    Args:
        passive: The passive definition.

    Returns:
        JSON-compatible content in the passive format.
    """
    return PassiveFile.from_def(passive).model_dump(mode="json", by_alias=True)


def save_passive(passive: PassiveDef, directory: Path) -> Path:
    """Write a passive definition to <directory>/<id>.json, replacing any file.

    Args:
        passive: The passive definition.
        directory: Where to write the file; created if missing.

    Returns:
        The path of the written file.

    Raises:
        ContentFileError: If the passive cannot be described in the format.
    """
    path = directory / f"{passive.id}.json"
    try:
        file = PassiveFile.from_def(passive)
    except ValidationError as error:
        raise validation_error(path, error, PASSIVE_TAGGED) from error
    write_text(path, file.model_dump_json(by_alias=True, indent=2))
    return path


def load_passive_catalog(
    directories: Iterable[Path],
) -> tuple[list[PassiveDef], list[ContentFileError]]:
    """Read every passive file in some directories, collecting errors.

    See files.load_catalog for the order and the handling of duplicate ids.
    """
    return load_catalog(directories, load_passive)


def load_passive_catalog_or_raise(directories: Iterable[Path]) -> list[PassiveDef]:
    """Read every passive file in some directories, failing on any invalid file.

    Raises:
        ExceptionGroup: With one ContentFileError per invalid file.
    """
    return load_catalog_or_raise(directories, load_passive)
