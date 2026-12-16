"""JSON Schemas of the files of the engine.

A schema describes a file format for whoever writes the files by hand or with
a tool: one for each kind of content (`KINDS`), one for commands and one for
replays. They are the schemas of the models that load the files, so the keys are
the ones the files use (aliases such as `if` and `not`, not the names of the
Python fields).

A schema says less than the engine checks. The rules written as code (no element
can be `physical`, a ball needs a radius of at least 1, `damage` takes exactly
one of `power` and `max_hp_percent`) and the checks across files are not in it.
Loading is strict about types, as a schema is: `"80"`, `true` and `100.0` are
not integers, and `1` is not a boolean.

Besides the types, a schema carries what a form needs to help whoever fills it:

- `description` of an object is the first paragraph of the docstring of its
  model; that of a property is its entry in the `Attributes:` section of the
  docstring of the model that declares the field (or of a base class).
- `x-refers-to` marks a property whose value is an id, a list of ids or a map
  keyed by ids that name something. Its value is a kind of content (a key of
  `KINDS`), `who` (a unit by id, or one of `RESERVED_WHO`), `unit` (a unit of
  the scenario by id), `variables`, `objectives` (of the scenario) or `stats` (a
  statistic, `resistance.<element id>` included). The id properties that name
  nothing are in `FREE_IDS`.
- `x-unit` marks a number, a list or a map of numbers with a unit: `percent`,
  `turns` or `cells`. For a map the unit is that of its values.
"""

import inspect
import re
from collections.abc import Iterator
from functools import cache
from typing import Any

from pydantic import BaseModel
from pydantic.json_schema import GenerateJsonSchema, JsonSchemaValue
from pydantic_core import core_schema

from src.engine.catalog import KINDS
from src.engine.defs.commands import COMMAND
from src.engine.replay import Replay

REFERS_TO: dict[tuple[str, str], str] = {
    ("Cost", "resource"): "resources",
    ("UnitDef", "skills"): "skills",
    ("UnitDef", "passives"): "passives",
    ("UnitDef", "resources"): "resources",
    ("Stats", "resistances"): "elements",
    ("StatsPatch", "resistances"): "elements",
    ("ScenarioUnit", "unit"): "units",
    ("ScenarioUnit", "skills"): "skills",
    ("ScenarioUnit", "passives"): "passives",
    ("ScenarioUnit", "resources"): "resources",
    ("BoardZone", "zone"): "zones",
    ("ModifierDef", "stat"): "stats",
    ("ActorFilter", "unit"): "unit",
    ("TriggerDef", "target"): "unit",
    ("TriggerDef", "skill"): "skills",
    ("TriggerDef", "status"): "statuses",
    ("TriggerDef", "resource"): "resources",
    ("HitFilter", "skill"): "skills",
    ("HitFilter", "element"): "elements",
    ("HpQ", "of"): "who",
    ("ResourceQ", "resource"): "resources",
    ("ResourceQ", "of"): "who",
    ("ChargesQ", "status"): "statuses",
    ("ChargesQ", "of"): "who",
    ("ChargingQ", "of"): "who",
    ("VariableQ", "variable"): "variables",
    ("TurnsQ", "of"): "who",
    ("HasStatusCond", "has_status"): "statuses",
    ("HasStatusCond", "of"): "who",
    ("UnitStateCond", "of"): "who",
    ("DamageEffect", "element"): "elements",
    ("ApplyStatusEffect", "status"): "statuses",
    ("RemoveStatusEffect", "status"): "statuses",
    ("RemoveChargesEffect", "status"): "statuses",
    ("CreateZoneEffect", "zone"): "zones",
    ("_ResourceStepEffect", "resource"): "resources",
    ("SetResourceEffect", "resource"): "resources",
    ("UseSkillEffect", "skill"): "skills",
    ("_SkillListEffect", "skill"): "skills",
    ("EnterEffect", "unit"): "unit",
    ("SetObjectiveEffect", "objective"): "objectives",
    ("SetVariableEffect", "variable"): "variables",
    ("AddVariableEffect", "variable"): "variables",
    ("ReactionEffectEntry", "to"): "who",
    ("MoveCommand", "unit"): "unit",
    ("SkillCommand", "unit"): "unit",
    ("SkillCommand", "skill"): "skills",
    ("SkillCommand", "target"): "unit",
    ("EndTurnCommand", "unit"): "unit",
}
"""Where an id names something: `(model, Python name of the property)` to what.

The property is looked up through the base classes of the model, so one entry
serves every model that inherits the field. The values are the ones of
`x-refers-to`, which `Ref.kind` of `refs.py` agrees with (a reference to an
element from a modifier of `resistance.<element id>` is `stats` here).
"""

FREE_IDS = frozenset(
    {
        ("ContentDef", "id"),
        ("ScenarioUnit", "id"),
        ("ScenarioDef", "variables"),
        ("ObjectiveDef", "id"),
        ("StatusDef", "group"),
        ("TriggerDef", "reason"),
        ("ExitEffect", "reason"),
        ("DialogueEffect", "id"),
    }
)
"""The id properties that name nothing, as `(model, Python name)` pairs.

They are ids the author invents: the id of a content or of a unit or objective
of a scenario, the names of the variables, the group of a status, the reasons
an effect gives and a trigger filters on, the name of a dialogue.
"""

_UNIT_OF_NAME = {
    "power": "percent",
    "chance": "percent",
    "percent": "percent",
    "outgoing_damage": "percent",
    "incoming_damage": "percent",
    "resistances": "percent",
    "radius": "cells",
    "max_distance": "cells",
    "vertical": "cells",
    "vertical_range": "cells",
    "movement_range": "cells",
    "jump": "cells",
    "turns": "turns",
    "turn_limit": "turns",
}
_UNIT_OF_SUFFIX = {"_percent": "percent", "_chance": "percent"}


def _unit_of(name: str) -> str | None:
    """Gives the unit of the numbers a property holds, by its name.

    Args:
        name: Python name of the property.

    Returns:
        `percent`, `turns` or `cells`; None for a property with no unit.
    """
    if name in _UNIT_OF_NAME:
        return _UNIT_OF_NAME[name]
    return next(
        (unit for suffix, unit in _UNIT_OF_SUFFIX.items() if name.endswith(suffix)),
        None,
    )


def _holds_integers(schema: JsonSchemaValue) -> bool:
    """Tells whether a property is an integer, or a map of them, or may be null.

    Args:
        schema: Schema of the property.

    Returns:
        True for `integer`, an `anyOf` with an integer in it and a map whose
        values are integers.
    """
    if schema.get("type") == "integer":
        return True
    options = [*schema.get("anyOf", []), *schema.get("patternProperties", {}).values()]
    return any(_holds_integers(option) for option in options)


@cache
def _attributes(model: type[BaseModel]) -> dict[str, str]:
    """Reads the `Attributes:` section of the docstring of a model.

    Args:
        model: The model.

    Returns:
        The entry of each attribute documented, by name; the lines of an entry
        are joined with spaces.
    """
    entries: dict[str, str] = {}
    lines = inspect.cleandoc(model.__doc__ or "").splitlines()
    if "Attributes:" not in lines:
        return entries
    name = None
    for line in lines[lines.index("Attributes:") + 1 :]:
        if line and not line.startswith(" "):
            break
        if found := re.fullmatch(r"    (\w+): (.*)", line):
            name = found[1]
            entries[name] = found[2]
        elif name is not None and line.strip():
            entries[name] += " " + line.strip()
    return entries


def _first_paragraph(model: type[BaseModel]) -> str | None:
    """Reads the first paragraph of the docstring of a model.

    Args:
        model: The model.

    Returns:
        Its lines joined with spaces; None if the model has no docstring.
    """
    doc = inspect.cleandoc(model.__doc__ or "")
    return " ".join(doc.split("\n\n")[0].split()) if doc else None


def _own_bases(model: type[BaseModel]) -> Iterator[type[BaseModel]]:
    """Lists a model and the base classes of the definitions.

    Args:
        model: The model.

    Yields:
        The model, then its base classes, up to but not including `BaseModel`.
    """
    for klass in model.__mro__:
        if klass is BaseModel:
            return
        yield klass


def _documented(model: type[BaseModel], name: str) -> str | None:
    """Finds the `Attributes:` entry of a property, in the model or a base class."""
    return next(
        (a[name] for k in _own_bases(model) if name in (a := _attributes(k))), None
    )


def _refers_to(model: type[BaseModel], name: str) -> str | None:
    """Finds what the id in a property names, in the model or a base class."""
    return next(
        (r for k in _own_bases(model) if (r := REFERS_TO.get((k.__name__, name)))),
        None,
    )


class _AnnotatedSchema(GenerateJsonSchema):
    """Generator that adds descriptions, `x-refers-to` and `x-unit`."""

    def model_schema(self, schema: core_schema.ModelSchema) -> JsonSchemaValue:
        """Generates the schema of a model with the annotations of its properties.

        Args:
            schema: The core schema.

        Returns:
            The schema, whose description is the first paragraph of the
            docstring of the model.
        """
        model: type[BaseModel] = schema["cls"]
        result = super().model_schema(schema)
        if (summary := _first_paragraph(model)) is not None:
            result["description"] = summary
        names = {f.alias or n: n for n, f in model.model_fields.items()}
        for alias, prop in result.get("properties", {}).items():
            name = names[alias]
            doc = _documented(model, name)
            kind = _refers_to(model, name)
            unit = _unit_of(name)
            if doc is not None:
                prop["description"] = doc
            if kind is not None:
                prop["x-refers-to"] = kind
            if unit is not None and _holds_integers(prop):
                prop["x-unit"] = unit
        return result


SCHEMA_KINDS = (*KINDS, "commands", "replays")
"""Names of the schemas: the kinds of content, then `commands` and `replays`."""


def schema_for(kind: str) -> dict[str, Any]:
    """Builds the JSON Schema of one kind of file.

    Args:
        kind: A kind of content (`skills`, `scenarios`...), `commands` (a
            command of any type) or `replays`.

    Returns:
        The schema, with the keys written as they are in the files.

    Raises:
        KeyError: If `kind` is not one of `SCHEMA_KINDS`.
    """
    if kind == "commands":
        return COMMAND.json_schema(by_alias=True, schema_generator=_AnnotatedSchema)
    model = Replay if kind == "replays" else KINDS[kind]
    return model.model_json_schema(by_alias=True, schema_generator=_AnnotatedSchema)


def all_schemas() -> dict[str, dict[str, Any]]:
    """Builds the schemas of every kind of file.

    Returns:
        The schemas by name, in the order of `SCHEMA_KINDS`.
    """
    return {kind: schema_for(kind) for kind in SCHEMA_KINDS}
