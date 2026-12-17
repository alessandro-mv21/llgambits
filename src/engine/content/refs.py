"""What contents refer to, and in which context each piece of them sits.

`walk_content` and `walk_scenario` visit every piece of a definition that can
name something or depend on who it is about: conditions, quantities, entries of
effects, triggers, modifiers, costs and the units of a scenario. Each piece
comes as a `Node` with the path of its field and the `Context` it is in, that
is who the context lets it name: whether there is a bearer ("I"), a source, an
event with a cause and a subject. `node_refs` lists the ids a node names.

On top of them, one walk goes from a scenario to the contents it leads to, in
two widths. `used_in` follows what the battle can put to use, and gives the
contents to validate against the scenario. `referenced_content` follows every
id, and gives the definitions that loading the scenario needs, which are those a
replay copies.

Example: the condition `{"has_status": "mark", "of": "other"}` in the `if` of
the first effect of a skill is the node `effects[0].if`, in the context of a
skill, and it names the status `mark` and the unit `other`.
"""

import copy
import re
from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import Any

from pydantic import ValidationError

from src.engine.catalog import KINDS, Catalog, parse_content
from src.engine.content.units import merge_unit
from src.engine.defs.conditions import (
    AllCond,
    AnyCond,
    ChargesQ,
    ChargingQ,
    CompareCond,
    Condition,
    HasStatusCond,
    HitCond,
    HpQ,
    NotCond,
    ResourceQ,
    TurnsQ,
    UnitStateCond,
    VariableQ,
)
from src.engine.defs.content import (
    Cost,
    PassiveDef,
    SkillDef,
    StatusDef,
    UnitDef,
    ZoneDef,
)
from src.engine.defs.effects import (
    AddVariableEffect,
    ApplyStatusEffect,
    CreateZoneEffect,
    DamageEffect,
    EnterEffect,
    GainResourceEffect,
    GiveSkillEffect,
    LoseResourceEffect,
    ReactionEffectEntry,
    RemoveChargesEffect,
    RemoveStatusEffect,
    SetObjectiveEffect,
    SetResourceEffect,
    SetVariableEffect,
    SkillEffectEntry,
    TakeSkillEffect,
    UseSkillEffect,
)
from src.engine.defs.reactions import ModifierDef, ReactionDef, TriggerDef
from src.engine.defs.scenario import BoardZone, ScenarioDef, ScenarioUnit


@dataclass(frozen=True)
class Context:
    """Who a piece of a definition can name, given where it sits.

    Attributes:
        label: What the piece belongs to, for error messages, such as `the
            scenario direction`.
        bearer: Whether there is an "I": the unit that has the passive or the
            status, that uses the skill, or that created the zone.
        source: Whether the effects have a source, which `damage` by `power`
            needs: the unit whose attack the power is a percentage of. The
            statuses and zones those effects give or create have one only if
            the effects do.
        other: Whether there is an "other" unit: the recipient of an effect or
            the other unit of an event or of a hit.
        events: Whether there is an event, so a cause and a subject.
        direction: Whether the piece belongs to the direction of the battle,
            the only place where some effects can be written.
        event: Name of the event the reaction answers, for the pieces of a
            reaction; None elsewhere.
    """

    label: str
    bearer: bool
    source: bool
    other: bool
    events: bool
    direction: bool
    event: str | None = None


SKILL = Context("a skill", True, True, True, False, False)
"""A skill: its user is the bearer and the source, the recipient is the other."""

MODIFIER = Context("a modifier", True, True, True, False, False)
"""A modifier of a passive or a status: its owner is the bearer."""

REACTION = Context("a reaction", True, True, True, True, False)
"""A reaction of a passive, or of a status or a zone that comes from a unit."""

SOURCELESS_STATUS = Context(
    "a status applied without a source", True, False, True, True, False
)
"""A status given by the direction, or by a zone or a status that has no
source: whoever has it is still its bearer."""

SOURCELESS_ZONE = Context(
    "a zone placed without a source", False, False, True, True, False
)
"""A zone that the scenario puts on the grid, or that its direction, another
such zone or a status without a source creates."""

DIRECTION = Context("the scenario direction", False, False, True, True, True)
"""The reactions of the scenario itself."""

OBJECTIVE = Context("an objective", False, False, False, False, False)
"""The condition of an objective: nothing is going on."""

FOLLOWED = ("statuses", "passives", "skills", "zones")
"""Kinds whose contents carry references of their own."""


@dataclass(frozen=True)
class Node:
    """A piece of a definition that names something or depends on its context.

    Attributes:
        field: Path of the piece inside the file, written like those of
            `field_path`; empty for the whole definition.
        value: The piece: a concrete node of a condition or a quantity, an
            entry of effects, a trigger, a modifier, a cost, a unit of a
            scenario, a board zone or a unit model.
        ctx: Context it sits in.
    """

    field: str
    value: object
    ctx: Context


@dataclass(frozen=True)
class Ref:
    """An id that a node names.

    Attributes:
        kind: A kind of content (a key of `KINDS`) or one of `who` (a unit by
            id or by role, such as `bearer`), `unit` (a unit by id), `variables`
            and `objectives` (of the scenario).
        id: The id.
        field: Path of the field that holds it.
        source: For a status or a zone, whether giving or creating it gives it
            a source.
        gives: Whether naming the id puts the content to use. A skill named by
            the filter of a trigger, by the condition about a hit or taken away
            from a unit is only looked up: nothing gives it to anyone.
    """

    kind: str
    id: str
    field: str
    source: bool = True
    gives: bool = True


def join(field: str, name: str) -> str:
    """Appends a name to the path of a field.

    Args:
        field: Path so far, possibly empty.
        name: Name or index to append, such as `of` or `[0]`.

    Returns:
        The longer path.
    """
    if not field:
        return name
    return f"{field}{name}" if name.startswith("[") else f"{field}.{name}"


def _conditions(field: str, condition: Condition, ctx: Context) -> Iterator[Node]:
    """Visits a condition and everything it contains.

    Args:
        field: Path of the condition.
        condition: The condition.
        ctx: Context it sits in.

    Yields:
        The condition, then its parts in the order they are written; a
        comparison is followed by its quantity.
    """
    yield Node(field, condition, ctx)
    if isinstance(condition, AllCond):
        for i, part in enumerate(condition.all):
            yield from _conditions(join(join(field, "all"), f"[{i}]"), part, ctx)
    elif isinstance(condition, AnyCond):
        for i, part in enumerate(condition.any):
            yield from _conditions(join(join(field, "any"), f"[{i}]"), part, ctx)
    elif isinstance(condition, NotCond):
        yield from _conditions(join(field, "not"), condition.not_, ctx)
    elif isinstance(condition, CompareCond):
        yield Node(join(field, "compare"), condition.compare, ctx)


def _entry(
    field: str, entry: SkillEffectEntry | ReactionEffectEntry, ctx: Context
) -> Iterator[Node]:
    """Visits an entry of effects and the condition of its `if`.

    Args:
        field: Path of the entry.
        entry: The entry.
        ctx: Context it sits in.

    Yields:
        The entry, then the parts of its condition.
    """
    yield Node(field, entry, ctx)
    if entry.if_ is not None:
        yield from _conditions(join(field, "if"), entry.if_, ctx)


def _reactions(
    field: str, reactions: list[ReactionDef], ctx: Context
) -> Iterator[Node]:
    """Visits reactions: triggers, conditions and entries of effects.

    Args:
        field: Path of the list of reactions.
        reactions: The reactions.
        ctx: Context of the owner; each reaction adds its own event.

    Yields:
        The nodes of each reaction in order: trigger, condition, entries.
    """
    for i, reaction in enumerate(reactions):
        where = join(field, f"[{i}]")
        inside = replace(ctx, event=reaction.trigger.event)
        yield Node(join(where, "trigger"), reaction.trigger, inside)
        if reaction.condition is not None:
            yield from _conditions(join(where, "condition"), reaction.condition, inside)
        for j, entry in enumerate(reaction.effects):
            yield from _entry(join(where, f"effects[{j}]"), entry, inside)


def _modifiers(modifiers: list[ModifierDef]) -> Iterator[Node]:
    """Visits modifiers with their `per` and `if`.

    Args:
        modifiers: The modifiers of a passive or a status.

    Yields:
        Each modifier followed by the nodes of its quantity and condition.
    """
    for i, modifier in enumerate(modifiers):
        where = f"modifiers[{i}]"
        yield Node(where, modifier, MODIFIER)
        if modifier.per is not None:
            yield Node(join(where, "per"), modifier.per, MODIFIER)
        if modifier.if_ is not None:
            yield from _conditions(join(where, "if"), modifier.if_, MODIFIER)


def walk_content(definition: object, *, source: bool = True) -> Iterator[Node]:
    """Visits the pieces of a skill, a passive, a status, a zone or a unit model.

    Args:
        definition: The definition. Elements and resources have nothing to
            visit.
        source: For a status or a zone, whether it comes from a unit. A status
            has a bearer either way, and a source only if it does; a zone
            without one has neither a bearer nor a source. Ignored for the
            other kinds.

    Yields:
        The nodes, in the order of the file.
    """
    if isinstance(definition, SkillDef):
        for i, cost in enumerate(definition.costs):
            yield Node(f"costs[{i}]", cost, SKILL)
        for i, entry in enumerate(definition.effects):
            yield from _entry(f"effects[{i}]", entry, SKILL)
    elif isinstance(definition, PassiveDef | StatusDef):
        yield from _modifiers(definition.modifiers)
        sourceless = isinstance(definition, StatusDef) and not source
        ctx = SOURCELESS_STATUS if sourceless else REACTION
        yield from _reactions("reactions", definition.reactions, ctx)
    elif isinstance(definition, ZoneDef):
        ctx = REACTION if source else SOURCELESS_ZONE
        yield from _reactions("reactions", definition.reactions, ctx)
    elif isinstance(definition, UnitDef):
        yield Node("", definition, OBJECTIVE)


def walk_scenario(scenario: ScenarioDef) -> Iterator[Node]:
    """Visits the pieces of a scenario.

    Args:
        scenario: The scenario.

    Yields:
        Its units, its reserve, its zones on the board, its objectives and
        its direction.
    """
    for i, unit in enumerate(scenario.units):
        yield Node(f"units[{i}]", unit, OBJECTIVE)
    for i, unit in enumerate(scenario.reserve):
        yield Node(f"reserve[{i}]", unit, OBJECTIVE)
    if scenario.board is not None:
        for i, zone in enumerate(scenario.board.zones):
            yield Node(f"board.zones[{i}]", zone, OBJECTIVE)
    for i, objective in enumerate(scenario.objectives):
        yield from _conditions(
            f"objectives[{i}].condition", objective.condition, OBJECTIVE
        )
    yield from _reactions("direction", scenario.direction, DIRECTION)


def _unit_refs(field: str, unit: ScenarioUnit | UnitDef) -> Iterator[Ref]:
    """Lists what a unit of a scenario or a unit model names.

    Args:
        field: Path of the unit.
        unit: The unit or the model.

    Yields:
        The unit model, skills, passives, resources and elements.
    """
    if isinstance(unit, ScenarioUnit):
        if unit.unit is not None:
            yield Ref("units", unit.unit, join(field, "unit"))
        resistances = unit.stats.resistances if unit.stats is not None else None
    else:
        resistances = unit.stats.resistances
    for i, skill in enumerate(unit.skills or []):
        yield Ref("skills", skill, join(field, f"skills[{i}]"))
    for i, passive in enumerate(unit.passives or []):
        yield Ref("passives", passive, join(field, f"passives[{i}]"))
    for resource in unit.resources:
        yield Ref("resources", resource, join(field, f"resources.{resource}"))
    for element in resistances or {}:
        yield Ref("elements", element, join(field, f"stats.resistances.{element}"))


def _effect_refs(field: str, effect: object, ctx: Context) -> Iterator[Ref]:
    """Lists what an effect names.

    Args:
        field: Path of the effect.
        effect: The effect.
        ctx: Context it sits in, which tells whether the status it gives or
            the zone it creates has a source.

    Yields:
        The element, status, zone, resource, skill, unit, variable or
        objective the effect names.
    """
    match effect:
        case DamageEffect(element=element) if element != "physical":
            yield Ref("elements", element, join(field, "element"))
        case ApplyStatusEffect():
            yield Ref("statuses", effect.status, join(field, "status"), ctx.source)
        case RemoveStatusEffect() | RemoveChargesEffect():
            yield Ref("statuses", effect.status, join(field, "status"))
        case CreateZoneEffect():
            yield Ref("zones", effect.zone, join(field, "zone"), ctx.source)
        case GainResourceEffect() | LoseResourceEffect() | SetResourceEffect():
            yield Ref("resources", effect.resource, join(field, "resource"))
        case UseSkillEffect() | GiveSkillEffect():
            yield Ref("skills", effect.skill, join(field, "skill"))
        case TakeSkillEffect():
            yield Ref("skills", effect.skill, join(field, "skill"), gives=False)
        case EnterEffect():
            yield Ref("unit", effect.unit, join(field, "unit"))
        case SetObjectiveEffect():
            yield Ref("objectives", effect.objective, join(field, "objective"))
        case SetVariableEffect() | AddVariableEffect():
            yield Ref("variables", effect.variable, join(field, "variable"))


def _trigger_refs(field: str, trigger: TriggerDef) -> Iterator[Ref]:
    """Lists what a trigger names.

    Args:
        field: Path of the trigger.
        trigger: The trigger.

    Yields:
        The units of its filters and the skill, status and resource it is
        about.
    """
    for role in ("cause", "subject"):
        actor = getattr(trigger, role)
        if actor is not None and actor.unit is not None:
            yield Ref("unit", actor.unit, join(join(field, role), "unit"))
    if trigger.target is not None:
        yield Ref("unit", trigger.target, join(field, "target"))
    if trigger.skill is not None:
        yield Ref("skills", trigger.skill, join(field, "skill"), gives=False)
    if trigger.status is not None:
        yield Ref("statuses", trigger.status, join(field, "status"))
    if trigger.resource is not None:
        yield Ref("resources", trigger.resource, join(field, "resource"))


def node_refs(node: Node) -> Iterator[Ref]:
    """Lists the ids a node names.

    The element `physical` is part of the rules and not a content, so it is
    never listed.

    Args:
        node: The node.

    Yields:
        One reference for each id the node holds, with the path of its field.
    """
    value, field = node.value, node.field
    match value:
        case HasStatusCond():
            yield Ref("statuses", value.has_status, join(field, "has_status"))
            yield Ref("who", value.of, join(field, "of"))
        case UnitStateCond() | HpQ() | ChargingQ():
            yield Ref("who", value.of, join(field, "of"))
        case HitCond():
            if value.hit.skill is not None:
                yield Ref(
                    "skills", value.hit.skill, join(field, "hit.skill"), gives=False
                )
            element = value.hit.element
            if element is not None and element != "physical":
                yield Ref("elements", element, join(field, "hit.element"))
        case ResourceQ():
            yield Ref("resources", value.resource, join(field, "resource"))
            yield Ref("who", value.of, join(field, "of"))
        case ChargesQ():
            yield Ref("statuses", value.status, join(field, "status"))
            yield Ref("who", value.of, join(field, "of"))
        case VariableQ():
            yield Ref("variables", value.variable, join(field, "variable"))
        case TurnsQ() if value.of is not None:
            yield Ref("who", value.of, join(field, "of"))
        case Cost():
            yield Ref("resources", value.resource, join(field, "resource"))
        case ModifierDef() if value.stat.startswith("resistance."):
            element = value.stat.removeprefix("resistance.")
            yield Ref("elements", element, join(field, "stat"))
        case TriggerDef():
            yield from _trigger_refs(field, value)
        case SkillEffectEntry():
            yield from _effect_refs(join(field, "effect"), value.effect, node.ctx)
        case ReactionEffectEntry():
            if value.to is not None:
                yield Ref("who", value.to, join(field, "to"))
            yield from _effect_refs(join(field, "effect"), value.effect, node.ctx)
        case ScenarioUnit() | UnitDef():
            yield from _unit_refs(field, value)
        case BoardZone():
            yield Ref("zones", value.zone, join(field, "zone"), False)


_Visit = tuple[str, str, bool]
"""A content reached by the walk: its kind, its id and, for a status or a zone,
whether it comes from a unit (True for the other kinds)."""


def _walk(catalog: Catalog, scenario: ScenarioDef, *, named: bool) -> set[_Visit]:
    """Goes from a scenario to every content it leads to, however indirectly.

    The units give their model, skills, passives, resources and the elements
    they resist, as merged; the resources that every unit has belong to all.
    The direction, the objectives and the zones on the board name more. Skills,
    passives, statuses and zones name in turn statuses, skills, zones,
    resources and elements, and are looked into for them.

    Args:
        catalog: Where everything is defined.
        scenario: The scenario.
        named: Whether to follow every id that loading needs to find, and not
            only those the battle can put to use: also the skills that are only
            looked up (see `Ref.gives`) and the lists of the unit models, which
            a unit of the scenario may replace.

    Returns:
        The contents reached, except the scenario itself. A status or a zone
        that both has a source and has none is there twice. A reference to an
        id that the catalog does not have is skipped.
    """
    followed = (*FOLLOWED, "units") if named else FOLLOWED
    visited: set[_Visit] = set()
    pending: list[_Visit] = []

    def add(kind: str, content_id: str, source: bool = True) -> None:
        if content_id not in getattr(catalog, kind):
            return
        visit = (kind, content_id, source if kind in ("statuses", "zones") else True)
        if visit not in visited:
            visited.add(visit)
            if kind in followed:
                pending.append(visit)

    def add_refs(node: Node) -> None:
        for ref in node_refs(node):
            if ref.kind in KINDS and (named or ref.gives):
                add(ref.kind, ref.id, ref.source)

    for resource in catalog.resources.values():
        if resource.all_units:
            add("resources", resource.id)
    for unit in (*scenario.units, *scenario.reserve):
        resolved, _ = merge_unit(catalog, unit)
        if unit.unit is not None:
            add("units", unit.unit)
        if resolved is None:
            continue
        for skill in resolved.skills:
            add("skills", skill)
        for passive in resolved.passives:
            add("passives", passive)
        for resource in resolved.resources:
            add("resources", resource)
        for element in resolved.stats.resistances:
            add("elements", element)
    for node in walk_scenario(scenario):
        if not isinstance(node.value, ScenarioUnit):
            add_refs(node)
    while pending:
        kind, content_id, source = pending.pop()
        for node in walk_content(getattr(catalog, kind)[content_id], source=source):
            add_refs(node)
    return visited


def used_in(catalog: Catalog, scenario: ScenarioDef) -> list[tuple[str, str, bool]]:
    """Lists the contents to look into that a scenario puts to use.

    These are the statuses, passives, skills and zones that the battle can
    have: skills given by the units or by the direction and those a reaction
    makes a unit use, statuses applied or read, zones. A skill that a trigger
    filters on, that a condition about a hit names or that `take a skill`
    removes is only named, and a unit model's own lists are not followed: a
    unit that replaces them does not use the ones of the model.

    Args:
        catalog: Where everything is defined.
        scenario: The scenario.

    Returns:
        Each content as kind, id and whether it comes from a unit, in the order
        of `FOLLOWED` and then of the catalog. A status or a zone that the
        scenario gives or places both with and without a source appears twice,
        the one with a source first.
    """
    visited = _walk(catalog, scenario, named=False)
    return [
        (kind, content_id, source)
        for kind in FOLLOWED
        for content_id in getattr(catalog, kind)
        for source in (True, False)
        if (kind, content_id, source) in visited
    ]


def referenced_content(catalog: Catalog, scenario_id: str) -> dict[str, list[str]]:
    """Lists every content a scenario refers to, for each kind.

    A content is referred to when the scenario names it or when something it
    refers to does, whether or not the battle can ever put it to use: a skill
    only named by a trigger, and whatever that skill names, is here, and so are
    the lists of a unit model that the scenario replaces. A catalog of these
    contents and the scenario loads as the whole one does, and the resources
    that every unit has are among them.

    Args:
        catalog: Where everything is defined.
        scenario_id: Id of the scenario.

    Returns:
        For each kind in `KINDS`, the ids referred to, in the order of the
        catalog. The scenario itself is among the scenarios.

    Raises:
        KeyError: If the catalog has no such scenario.
    """
    scenario = catalog.scenarios[scenario_id]
    found = {(kind, i) for kind, i, _ in _walk(catalog, scenario, named=True)}
    found.add(("scenarios", scenario_id))
    return {
        kind: [i for i in getattr(catalog, kind) if (kind, i) in found]
        for kind in KINDS
    }


def _step(token: str) -> int | str:
    """Reads one step of a path: `[2]` is an index and anything else a key."""
    return int(token[1:-1]) if token.startswith("[") else token


def _rename_at(data: object, field: str, old: str, new: str) -> None:
    """Replaces an id at the path of a field, in the raw data of a document.

    The field holds the id as its value, which for the modifier of an element
    is `resistance.<id>`, or has it as its key, as the amounts of the resources
    of a unit and its resistances do: then the key is renamed and stays where it
    was among the others.

    Args:
        data: The document, edited in place.
        field: Path of the field, as `Ref.field` writes it.
        old: Id to replace.
        new: Id that takes its place.
    """
    *parents, last = (_step(t) for t in re.findall(r"\[\d+\]|[^.\[\]]+", field))
    holder: Any = data
    for step in parents:
        holder = holder[step]
    value = holder[last]
    if value == old:
        holder[last] = new
    elif value == f"resistance.{old}":
        holder[last] = f"resistance.{new}"
    else:
        pairs = [(new if key == old else key, item) for key, item in holder.items()]
        holder.clear()
        holder.update(pairs)


def rename_references(
    kind: str, data: object, renamed_kind: str, old: str, new: str
) -> object | None:
    """Rewrites a document so that what named a content by `old` names `new`.

    The references are found with the walk of this module, on the definition
    the data validates as, and the data is edited at the paths it gives: the
    layout of the document, its key order and any key the definition does not
    carry stay as they are. A reference is an id in a list or as a value, or a
    key (the resources of a unit, its resistances), or, for an element, the
    end of `resistance.<id>` as the statistic of a modifier. The id of the
    content that is renamed is not a reference and is left as it is; neither
    are the units of a scenario that a trigger or a condition names, which are
    not contents. `new` must not be the id of another content.

    Args:
        kind: Kind of the document.
        data: The document; any JSON value, which has to validate as `kind`.
        renamed_kind: Kind of the content that changes id, a key of `KINDS`.
        old: Its id so far.
        new: Its new id.

    Returns:
        A copy of the document with the references replaced, or None if
        nothing in it changes.

    Raises:
        ValueError: If `data` does not validate as `kind`, so there is no
            definition to walk (`cannot read <kind>`), or if `renamed_kind`
            is not a kind of content.
    """
    if renamed_kind not in KINDS:
        raise ValueError(f"cannot rename {renamed_kind}")
    try:
        definition = parse_content(kind, data)
    except ValidationError, RecursionError:
        raise ValueError(f"cannot read {kind}") from None
    if isinstance(definition, ScenarioDef):
        nodes = walk_scenario(definition)
    else:
        nodes = walk_content(definition)
    fields = [
        ref.field
        for node in nodes
        for ref in node_refs(node)
        if ref.kind == renamed_kind and ref.id == old
    ]
    renamed = copy.deepcopy(data)
    for field in fields:
        _rename_at(renamed, field, old, new)
    return None if renamed == data else renamed
