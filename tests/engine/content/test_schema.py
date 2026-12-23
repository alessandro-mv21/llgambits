import json
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from src.engine.battle import Battle
from src.engine.catalog import KINDS, Catalog
from src.engine.content.loading import DEFAULT_ROOTS, load_catalog
from src.engine.content.refs import node_refs, walk_content, walk_scenario
from src.engine.content.schema import FREE_IDS, schema_for
from src.engine.controller import play_out
from src.engine.defs.base import ID_PATTERN
from src.engine.defs.reactions import EVENT_FILTERS, TRIGGER_EVENTS
from src.engine.events import EventKind

FIXTURES = Path(__file__).parents[1] / "fixtures" / "content"
CATALOGS = [load_catalog(DEFAULT_ROOTS), load_catalog([FIXTURES])]


def _models() -> dict[str, type[BaseModel]]:
    """Every model the schemas can name, by class name."""
    found: dict[str, type[BaseModel]] = {}
    pending = [BaseModel]
    while pending:
        for sub in pending.pop().__subclasses__():
            if sub.__module__.startswith("src.engine"):
                found[sub.__name__] = sub
            pending.append(sub)
    return found


MODELS = _models()


def _objects(kind: str):
    """Yields every object schema of a kind, the top level and `$defs` entries."""
    schema = schema_for(kind)
    yield schema
    yield from (d for d in schema.get("$defs", {}).values() if "properties" in d)


def _has_id_pattern(schema: Any) -> bool:
    """Tells whether a property is an id, a list of ids or a map keyed by ids."""
    if isinstance(schema, list):
        return any(_has_id_pattern(part) for part in schema)
    if not isinstance(schema, dict):
        return False
    if schema.get("pattern") == ID_PATTERN or ID_PATTERN in schema.get(
        "patternProperties", {}
    ):
        return True
    return any(_has_id_pattern(schema.get(key)) for key in ("anyOf", "items", "oneOf"))


def test_every_property_of_every_content_schema_has_a_description():
    for kind in KINDS:
        for obj in _objects(kind):
            assert obj.get("description"), f"{kind}: {obj['title']}"
            for name, prop in obj["properties"].items():
                assert prop.get("description"), f"{kind}: {obj['title']}.{name}"


def test_a_property_description_is_its_attributes_entry():
    damage = schema_for("skills")["$defs"]["DamageEffect"]
    assert damage["description"] == (
        "Damages a unit. In a skill it is a hit, anywhere else indirect damage."
    )
    assert damage["properties"]["power"]["description"] == (
        "Percentage of the attack of the source."
    )
    assert "Attributes:" not in json.dumps(schema_for("skills"))


def test_descriptions_join_lines_and_look_through_base_classes():
    skills = schema_for("skills")["$defs"]
    assert skills["SkillEffectEntry"]["properties"]["if"]["description"] == (
        "Condition that has to hold for the effect to act, written `if` in files."
    )
    assert skills["HealEffect"]["properties"]["amount"]["description"] == "Hit points."
    assert skills["HealEffect"]["description"] == "Gives hit points back to a unit."
    assert schema_for("elements")["properties"]["id"]["description"] == (
        "Identifier by which other contents name this one."
    )
    objectives = schema_for("scenarios")["properties"]["objectives"]["description"]
    assert objectives.startswith("What ends the battle, each with a different id. ")
    assert "\n" not in objectives


def test_every_id_property_refers_to_something_or_is_free():
    for kind in KINDS:
        for obj in _objects(kind):
            model = MODELS[obj["title"]]
            names = {f.alias or n: n for n, f in model.model_fields.items()}
            bases = {c.__name__ for c in model.__mro__}
            for alias, prop in obj["properties"].items():
                if not _has_id_pattern(prop):
                    continue
                free = any((base, names[alias]) in FREE_IDS for base in bases)
                assert ("x-refers-to" in prop) != free, f"{obj['title']}.{alias}"


def _resolve(root: dict[str, Any], schema: dict[str, Any]) -> list[dict[str, Any]]:
    """Follows `$ref` and the alternatives of a schema down to concrete ones."""
    if "$ref" in schema:
        target = root["$defs"][schema["$ref"].removeprefix("#/$defs/")]
        return _resolve(root, target)
    options = [*schema.get("anyOf", []), *schema.get("oneOf", [])]
    if options:
        return [c for option in options for c in _resolve(root, option)]
    return [schema]


def _holders(root: dict[str, Any], path: str) -> list[dict[str, Any]]:
    """Finds the properties that a path of a file goes through to its last field.

    Indexes go into lists and keys of a map into its values, so for the path of
    an id in a list it is the property that holds the list.
    """
    current: list[tuple[dict[str, Any], dict[str, Any] | None]] = [(root, None)]
    for token in re.findall(r"\[\d+\]|[^.\[\]]+", path):
        step = []
        for schema, holder in current:
            for option in _resolve(root, schema):
                if token.startswith("["):
                    if "items" in option:
                        step.append((option["items"], holder))
                elif token in option.get("properties", {}):
                    prop = option["properties"][token]
                    step.append((prop, prop))
                elif "patternProperties" in option:
                    (value,) = option["patternProperties"].values()
                    step.append((value, holder))
        current = step
    return [holder for _, holder in current if holder is not None]


def _nodes(catalog: Catalog):
    """Yields every node of every content of a catalog with the kind it is in."""
    for kind in ("skills", "passives", "statuses", "zones", "units"):
        for definition in getattr(catalog, kind).values():
            for node in walk_content(definition):
                yield kind, node
    for scenario in catalog.scenarios.values():
        for node in walk_scenario(scenario):
            yield "scenarios", node


def test_the_annotations_agree_with_the_reference_walk():
    schemas = {kind: schema_for(kind) for kind in KINDS}
    checked = 0
    for catalog in CATALOGS:
        for kind, node in _nodes(catalog):
            for ref in node_refs(node):
                holders = _holders(schemas[kind], ref.field)
                assert holders, f"{kind}: {ref.field}"
                expected = "stats" if ref.field.endswith("stat") else ref.kind
                for holder in holders:
                    assert holder.get("x-refers-to") == expected, f"{kind}: {ref}"
                checked += 1
    assert checked > 100


def test_numbers_with_a_unit():
    skills = schema_for("skills")
    assert skills["properties"]["max_distance"]["x-unit"] == "cells"
    assert skills["$defs"]["DamageEffect"]["properties"]["power"]["x-unit"] == "percent"
    assert (
        skills["$defs"]["ApplyStatusEffect"]["properties"]["turns"]["x-unit"] == "turns"
    )
    percent = {"power", "chance", "percent", "outgoing_damage", "incoming_damage"}
    cells = {
        "radius",
        "max_distance",
        "vertical",
        "vertical_range",
        "movement_range",
        "jump",
    }
    seen = set()
    for kind in KINDS:
        for obj in _objects(kind):
            for name, prop in obj["properties"].items():
                numeric = json.dumps(prop).count('"integer"') > 0
                if name in cells and numeric:
                    expected = "cells"
                elif numeric and (
                    name in percent
                    or name.endswith(("_percent", "_chance"))
                    or name == "resistances"
                ):
                    expected = "percent"
                elif name in {"turns", "turn_limit"} and numeric:
                    expected = "turns"
                else:
                    expected = None
                assert prop.get("x-unit") == expected, f"{obj['title']}.{name}"
                seen.add(expected)
    assert seen == {"cells", "percent", "turns", None}


def test_a_boolean_called_percent_has_no_unit():
    quantity = schema_for("statuses")["$defs"]["HpQ"]
    assert "x-unit" not in quantity["properties"]["percent"]


def _filters_of(event) -> set[str]:
    """The filters of a trigger that could match an event, from what it carries."""
    found = set()
    if event.cause is not None:
        found |= {"cause", "role"}
    if event.subject is not None:
        found |= {"subject", "role"}
    skill = event.hit.skill if event.hit is not None else event.data.get("skill")
    if skill is not None:
        found.add("skill")
    found |= {k for k in ("status", "resource", "reason", "outcome") if k in event.data}
    if event.kind is EventKind.SKILL_USED:
        found.add("recipient")
    return found


def test_event_filters_cover_what_events_carry():
    assert set(EVENT_FILTERS) == TRIGGER_EVENTS
    seen: set[str] = set()
    for catalog in CATALOGS:
        for scenario in catalog.scenarios:
            fight = Battle.create(catalog, scenario, seed=1)
            fight.start()
            play_out(fight)
            for event in fight.state.log:
                found = _filters_of(event)
                if event.kind.value in TRIGGER_EVENTS:
                    seen.add(event.kind.value)
                    assert found <= EVENT_FILTERS[event.kind.value], event
                    assert found - {"recipient", "outcome"} <= EVENT_FILTERS["any"]
                if event.kind is EventKind.DAMAGE and event.hit is not None:
                    assert {"cause", "subject", "skill"} <= EVENT_FILTERS["hit_dealt"]
                    assert {"cause", "subject", "skill"} <= EVENT_FILTERS["hit_taken"]
                    assert found - {"role"} <= EVENT_FILTERS["hit_dealt"]
    assert len(seen) > 15


def test_event_filters_respect_the_rules_of_the_trigger():
    for event in ("hit_dealt", "hit_taken"):
        assert "role" not in EVENT_FILTERS[event]
    assert {e for e, f in EVENT_FILTERS.items() if "recipient" in f} == {"skill_used"}
    assert {e for e, f in EVENT_FILTERS.items() if "outcome" in f} == {"hit_concluded"}
