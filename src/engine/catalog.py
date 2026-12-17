"""Catalog: every content of a loaded set of files, by kind and id."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Self

from src.engine.defs.content import (
    ContentDef,
    ElementDef,
    PassiveDef,
    ResourceDef,
    SkillDef,
    StatusDef,
    UnitDef,
    ZoneDef,
)
from src.engine.defs.scenario import ScenarioDef

KINDS: dict[str, type[ContentDef]] = {
    "elements": ElementDef,
    "resources": ResourceDef,
    "statuses": StatusDef,
    "passives": PassiveDef,
    "skills": SkillDef,
    "zones": ZoneDef,
    "units": UnitDef,
    "scenarios": ScenarioDef,
}
"""Kinds of content: the name of the folder, and the model of its files."""

SINGULAR: dict[str, str] = {
    "elements": "element",
    "resources": "resource",
    "statuses": "status",
    "passives": "passive",
    "skills": "skill",
    "zones": "zone",
    "units": "unit model",
    "scenarios": "scenario",
}
"""Each kind in the singular, as messages name it. A unit is a model that
scenarios place, hence `unit model`."""


def parse_content(kind: str, data: object) -> ContentDef:
    """Validates the data of a file as a content of a kind.

    The validation is strict, as loading is: a number is not a string, nor a
    boolean, nor a float with a fraction (`"80"`, `true` and `100.0` are not
    integers).

    Args:
        kind: A kind of content, a key of `KINDS`.
        data: What the file holds once parsed; any JSON value.

    Returns:
        The definition.

    Raises:
        pydantic.ValidationError: If the data is not a valid content of the
            kind, whatever it is made of.
        KeyError: If `kind` is not a key of `KINDS`.
    """
    return KINDS[kind].model_validate_json(json.dumps(data), strict=True)


@dataclass(frozen=True)
class Catalog:
    """Every content a battle can name, as loaded from files.

    Each mapping goes from id to definition and keeps the order the contents
    were loaded in. Nothing changes a catalog or its definitions once built,
    so a deep copy of a catalog is the catalog itself: copies of a battle
    state share it.

    Attributes:
        elements: Elements by id.
        resources: Resources by id.
        statuses: Statuses by id.
        passives: Passives by id.
        skills: Skills by id.
        zones: Zones by id.
        units: Unit models by id.
        scenarios: Scenarios by id.
        paths: File each content was read from, by kind and id; the kind is
            the name of the field above, such as `skills`.
    """

    elements: Mapping[str, ElementDef]
    resources: Mapping[str, ResourceDef]
    statuses: Mapping[str, StatusDef]
    passives: Mapping[str, PassiveDef]
    skills: Mapping[str, SkillDef]
    zones: Mapping[str, ZoneDef]
    units: Mapping[str, UnitDef]
    scenarios: Mapping[str, ScenarioDef]
    paths: Mapping[tuple[str, str], str]

    def __deepcopy__(self, memo: dict[int, Any] | None = None) -> Self:
        """Returns the catalog itself, which is safe to share.

        Args:
            memo: Objects already copied, unused.

        Returns:
            This same object.
        """
        return self
