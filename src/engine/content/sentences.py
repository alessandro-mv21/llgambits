"""Content told as sentences of English, for people who read or write it.

Where `describe.py` narrates what happened in a battle, this module says what a
definition does, so an editor can show it beside the fields and the command line
can print it. Every function takes a `Namer`, the way to turn the ids that a
definition names into display names, and never needs a battle.

Conventions of the sentences:

- Present tense, and one sentence for each entry of a list, ending with a period.
- Contents are written with their `name`, never their id; ids that name nothing
  (reasons, groups, variables, objectives) are written as they are.
- A number comes with its unit: `250% of attack`, `3 turns`, `10 cells`.
- A condition is a clause that goes after `if` (reactions and effects) or
  `while` (modifiers); it is built from the point of view of the bearer, so
  `bearer`, `other`, `cause` and `subject` read as `the bearer`, `the other`,
  `the cause` and `the subject`.
- Field names do not appear. A sentence says what the engine does with the
  value, not where the value is written.

Examples, from the example project:

    When its turn starts, the bearer loses 5% of its maximum HP.
    Outgoing damage ×150% while the bearer's HP is below 10%.
    Deals Fire damage at 250% of attack to an enemy within 10 cells.
    Up to 10, starts at 3, +1 each turn. Every unit has it.
"""

import json
from collections.abc import Callable, Mapping, Sequence
from types import MappingProxyType
from typing import Any, get_args

from src.engine.catalog import KINDS, Catalog
from src.engine.content.schema import unit_of
from src.engine.defs.base import RESERVED_WHO, Relation, UnitStatus
from src.engine.defs.conditions import (
    AllCond,
    AnyCond,
    ChargesQ,
    ChargingQ,
    CompareCond,
    Condition,
    CountQ,
    ElevationDiffQ,
    HasStatusCond,
    HitCond,
    HpQ,
    NotCond,
    Quantity,
    RelationCond,
    ResourceQ,
    TurnsQ,
    UnitStateCond,
    VariableQ,
)
from src.engine.defs.content import (
    ContentDef,
    Cost,
    ElementDef,
    PassiveDef,
    ResourceDef,
    ResourcePatch,
    SkillDef,
    StatusDef,
    UnitDef,
    ZoneDef,
)
from src.engine.defs.effects import (
    AddVariableEffect,
    AdvanceTurnEffect,
    ApplyStatusEffect,
    CancelChargingEffect,
    CancelHitEffect,
    CreateZoneEffect,
    DamageEffect,
    DelayTurnEffect,
    DialogueEffect,
    EffectDef,
    EnterEffect,
    ExitEffect,
    ExtraTurnEffect,
    GainResourceEffect,
    GiveSkillEffect,
    HealEffect,
    LoseHpEffect,
    LoseResourceEffect,
    ReactionEffectEntry,
    ReduceHitEffect,
    RemoveChargesEffect,
    RemoveStatusEffect,
    ReviveEffect,
    SetObjectiveEffect,
    SetResourceEffect,
    SetVariableEffect,
    SkillEffectEntry,
    TakeSkillEffect,
    UseSkillEffect,
)
from src.engine.defs.reactions import ActorFilter, ModifierDef, ReactionDef, TriggerDef
from src.engine.defs.scenario import ObjectiveDef, ScenarioDef, ScenarioUnit
from src.engine.defs.stats import BASE_STATS, Stats, StatsPatch
from src.engine.describe import cell_text, duration, plural

Namer = Callable[[str, str], str]
"""Gives the display name of something a definition names.

It takes the kind and the id. The kind is one of `KINDS` (`skills`, `units` for
a unit model...), `who` for a unit named by id or by a word of `RESERVED_WHO`,
`unit` for a unit of the scenario named by id, or `variables`, `objectives` and
`stats` for the rest. It returns the id itself for what it cannot name.
"""

ENTRY_LISTS: Mapping[str, tuple[str, ...]] = MappingProxyType(
    {
        "elements": (),
        "resources": (),
        "statuses": ("modifiers", "reactions"),
        "passives": ("modifiers", "reactions"),
        "skills": ("effects", "costs"),
        "zones": ("reactions",),
        "units": (),
        "scenarios": ("units", "reserve", "objectives", "direction"),
    }
)
"""For each kind of content, the top-level lists described entry by entry."""

_OPS = {
    "<": "is below",
    "<=": "is at most",
    "=": "is",
    ">=": "is at least",
    ">": "is above",
}
_STATES = {
    UnitStatus.ON_FIELD: "is on the field",
    UnitStatus.KO: "is knocked out",
    UnitStatus.EXITED: "has left the battle",
    UnitStatus.RESERVE: "is in the reserve",
}
_STATES_OF_A_GROUP = {
    UnitStatus.ON_FIELD: " on the field",
    UnitStatus.KO: " knocked out",
    UnitStatus.EXITED: " that have left the battle",
    UnitStatus.RESERVE: " in the reserve",
}
_RELATIONS_TO_THE_BEARER = {
    Relation.SELF: "the bearer itself",
    Relation.ALLY: "an ally of the bearer",
    Relation.ENEMY: "an enemy of the bearer",
}
_RELATIONS_TO_THE_USER = {
    Relation.SELF: "the user",
    Relation.ALLY: "an ally",
    Relation.ENEMY: "an enemy",
}
_RELATIONS_AS_GROUPS = {
    Relation.SELF: "the bearer",
    Relation.ALLY: "allies",
    Relation.ENEMY: "enemies",
}
_LIMITS = {
    "once_per_turn": "at most once per turn",
    "once_per_battle": "at most once per battle",
}
_EVENT_LINES = {
    "battle_started": "the battle starts",
    "turn_started": "{sp} turn starts",
    "turn_skipped": "{sp} turn is skipped by {status}",
    "turn_closing": "{sp} turn is about to end",
    "turn_ended": "{sp} turn ends",
    "skill_used": "{c} uses {skill}{on}",
    "charge_started": "{c} starts charging {skill}",
    "charge_canceled": "the charge of {skill} by {c} is canceled",
    "unit_turned": "{s} turns",
    "step": "{s} takes a step",
    "hit_evaded": "{s} evades {hit}",
    "hit_incoming": "{hit} is about to land on {s}",
    "hit_absorbed": "{s} absorbs {hit}",
    "hit_concluded": "{hit} on {s} concludes{outcome}",
    "damage": "{s} takes damage{from_}{with_skill}",
    "heal": "{s} is healed{by}",
    "hp_lost": "{s} loses HP{from_}",
    "hp_capped": "{sp} HP is capped",
    "knocked_out": "{s} is knocked out{by}",
    "revived": "{s} is revived{by}",
    "status_applied": "{s} gets {status}{from_}",
    "status_removed": "{s} loses {status}",
    "charges_changed": "the charges of {status} on {s} change",
    "zone_created": "a zone is created{by}",
    "zone_removed": "a zone disappears",
    "resource_changed": "{sp} amount of {resource} changes{by}",
    "readiness_changed": "{sp} readiness changes{by}",
    "extra_turn": "{s} gets an extra turn{from_}",
    "dialogue": "a dialogue is said",
    "variable_changed": "a variable changes",
    "unit_entered": "{s} enters the battle",
    "unit_exited": "{s} leaves the battle{from_}",
    "objective_changed": "an objective turns on or off",
    "battle_ended": "the battle ends",
    "any": "something happens{to}{because}",
    "hit_dealt": "{c} deals a hit{to}{with_skill}",
    "hit_taken": "{s} takes a hit{from_}{with_skill}",
}
"""How a trigger reads for each event it can listen to.

The fields are filled by `_trigger_line`: `s` and `c` are the subject and the
cause (`someone` when the trigger does not say), `sp` the possessive of the
subject, `skill`, `status` and `resource` the thing the trigger filters on or
a generic noun, and the others the phrases that go with a cause or a subject.
"""


def catalog_namer(catalog: Catalog) -> Namer:
    """Builds the namer that reads names from a catalog.

    Args:
        catalog: The contents whose names are used.

    Returns:
        A namer that gives the `name` of a content of any kind of `KINDS`,
        `the bearer`, `the other`, `the cause` or `the subject` for the words
        of `RESERVED_WHO`, and the id itself for everything else.
    """

    def name(kind: str, id: str) -> str:
        if kind == "who" and id in RESERVED_WHO:
            return f"the {id}"
        if kind in KINDS:
            content = getattr(catalog, kind).get(id)
            if content is not None:
                return content.name
        return id

    return name


def with_units(name: Namer, scenario: ScenarioDef) -> Namer:
    """Wraps a namer so that the units of a scenario are known by their names.

    Args:
        name: The namer to wrap.
        scenario: The scenario whose units, reserve included, get a name.

    Returns:
        A namer that, for `who` and `unit`, gives the name of the unit with
        that id in the scenario (see `describe_unit`) and defers to `name` for
        everything else.
    """
    labels = {
        unit.id: _unit_label(unit, name)
        for unit in (*scenario.units, *scenario.reserve)
    }

    def named(kind: str, id: str) -> str:
        if kind in ("who", "unit") and id in labels:
            return labels[id]
        return name(kind, id)

    return named


def _unit_label(unit: ScenarioUnit, name: Namer) -> str:
    """Gives what a unit of a scenario is called: its name, its model's or its id."""
    if unit.name:
        return unit.name
    return name("units", unit.unit) if unit.unit else unit.id


def _join(parts: Sequence[str], word: str = "and") -> str:
    """Joins phrases as a list: `a`, `a and b`, `a, b and c`."""
    if len(parts) <= 1:
        return "".join(parts)
    return f"{', '.join(parts[:-1])} {word} {parts[-1]}"


def _capitalize(text: str) -> str:
    """Upper-cases the first letter, leaving the rest as it is."""
    return text[:1].upper() + text[1:]


def _sentence(text: str) -> str:
    """Turns a clause into a sentence: capital letter and period."""
    return f"{_capitalize(text)}."


def _poss(owner: str | None) -> str:
    """Writes the possessive of a noun phrase: `its`, `Boss's`, `someone's`."""
    if owner is None:
        return "someone's"
    return "its" if owner == "it" else f"{owner}'s"


def _with_unit(value: int, unit: str | None) -> str:
    """Writes a number with its unit; a positive value gets no sign."""
    match unit:
        case "percent":
            return f"{value}%"
        case "cells":
            return plural(value, "cell")
        case "turns":
            return plural(value, "turn")
        case _:
            return str(value)


def _stat_words(stat: str, name: Namer) -> str:
    """Writes the name of a statistic in lower case: `max HP`, `Fire resistance`."""
    if stat.startswith("resistance."):
        return f"{name('elements', stat.removeprefix('resistance.'))} resistance"
    return " ".join("HP" if word == "hp" else word for word in stat.split("_"))


def _stat_unit(stat: str) -> str | None:
    """Gives the unit of a statistic: `percent`, `cells` or None."""
    return "percent" if stat.startswith("resistance.") else unit_of(stat)


def _quantity(quantity: Quantity, name: Namer) -> tuple[str, str]:
    """Writes a quantity as a noun phrase.

    Args:
        quantity: The quantity.
        name: How to name what it reads.

    Returns:
        The phrase, and the unit to write after a number it is compared with:
        `%` for a quantity read as a percentage, else nothing.
    """
    match quantity:
        case HpQ(of=of, percent=percent):
            return f"{name('who', of)}'s HP", "%" if percent else ""
        case ResourceQ(resource=resource, of=of, percent=percent):
            phrase = f"{name('who', of)}'s {name('resources', resource)}"
            return phrase, "%" if percent else ""
        case ChargesQ(status=status, of=of):
            phrase = f"the number of charges of {name('statuses', status)} on {name('who', of)}"
            return phrase, ""
        case ChargingQ(of=of):
            return f"the number of actions {name('who', of)} is charging", ""
        case VariableQ(variable=variable):
            return f"the variable {name('variables', variable)}", ""
        case TurnsQ(of=of):
            if of is None:
                return "the number of turns started in the battle", ""
            return f"the number of turns {name('who', of)} has started", ""
        case CountQ():
            return _count(quantity), ""
        case ElevationDiffQ():
            bearer, other = name("who", "bearer"), name("who", "other")
            return f"the elevation of {bearer} above {other}", ""


def _count(quantity: CountQ) -> str:
    """Writes the number of units in a group."""
    if quantity.team is not None:
        group = f"{quantity.team} units"
    else:
        group = _join([_RELATIONS_AS_GROUPS[r] for r in quantity.sides or []], "or")
    cells = ""
    if quantity.cells is not None:
        cells = f" standing on {_join([cell_text(c) for c in quantity.cells], 'or')}"
    return f"the number of {group}{_STATES_OF_A_GROUP[quantity.state]}{cells}"


def describe_condition(condition: Condition, name: Namer) -> str:
    """Writes a condition as a clause, to go after `if` or `while`.

    A condition inside `all` and `any` that is itself a group, or a negation, is
    put in parentheses, so that `and` and `or` never mix; so is a group or a
    negation under a negation, so that `it is not true that (A and B)` is not
    read as `(it is not true that A) and B`.

    Args:
        condition: The condition.
        name: How to name what it reads.

    Returns:
        The clause, in lower case and without a period: `the bearer's HP is
        below 10%`.
    """
    match condition:
        case AllCond(all=parts):
            return _group(parts, "and", "always", name)
        case AnyCond(any=parts):
            return _group(parts, "or", "never", name)
        case NotCond(not_=inner):
            text = describe_condition(inner, name)
            if _needs_parentheses(inner):
                text = f"({text})"
            return f"it is not true that {text}"
        case CompareCond(compare=quantity, op=op, value=value):
            phrase, unit = _quantity(quantity, name)
            return f"{phrase} {_OPS[op]} {value}{unit}"
        case HasStatusCond(has_status=status, of=of):
            return f"{name('who', of)} has {name('statuses', status)}"
        case UnitStateCond(unit_state=state, of=of):
            return f"{name('who', of)} {_STATES[state]}"
        case RelationCond(relation=relation):
            kinds = _join([_RELATIONS_TO_THE_BEARER[r] for r in relation], "or")
            return f"{name('who', 'other')} is {kinds}"
        case HitCond(hit=hit):
            facts: list[str] = []
            if hit.skill is not None:
                facts.append(f"is from {name('skills', hit.skill)}")
            if hit.tag is not None:
                facts.append("is made by a reaction")
            if hit.from_ is not None:
                facts.append(
                    f"comes from the {_join([d.value for d in hit.from_], 'or')}"
                )
            if hit.critical is not None:
                facts.append("is critical" if hit.critical else "is not critical")
            if hit.element is not None:
                facts.append(f"deals {_element(hit.element, name)} damage")
            return f"the hit {_join(facts)}" if facts else "there is a hit"


def _group(parts: Sequence[Condition], word: str, empty: str, name: Namer) -> str:
    """Writes the conditions of an `all` or an `any` joined by `and` or `or`."""
    if not parts:
        return empty
    texts = [
        f"({describe_condition(part, name)})"
        if _needs_parentheses(part)
        else describe_condition(part, name)
        for part in parts
    ]
    return _join(texts, word)


def _needs_parentheses(condition: Condition) -> bool:
    """Tells whether a condition inside a group could be misread without them.

    Returns:
        True for a negation and for a group of more than one condition.
    """
    match condition:
        case NotCond():
            return True
        case AllCond(all=parts) | AnyCond(any=parts):
            return len(parts) > 1
        case _:
            return False


def _element(element: str, name: Namer) -> str:
    """Writes an element: `physical` as it is, the others by their names."""
    return element if element == "physical" else name("elements", element)


def _hp_amount(effect: LoseHpEffect | HealEffect | ReviveEffect) -> str:
    """Writes how many hit points an effect moves: a number or a share of the maximum."""
    if effect.amount is not None:
        return f"{effect.amount} HP"
    return f"{effect.max_hp_percent}% of its maximum HP"


def _effect(effect: EffectDef, to: str, name: Namer) -> str:
    """Writes what an effect does, as a clause that starts with a verb or its subject.

    Args:
        effect: The effect.
        to: Phrase for what it acts on, such as `an enemy` or `the bearer`;
            empty for an effect that acts on nothing (`NO_RECIPIENT`).
        name: How to name what it mentions.

    Returns:
        The clause, in lower case: `deals Fire damage at 250% of attack to an
        enemy`, `the bearer loses 5% of its maximum HP`.
    """
    match effect:
        case DamageEffect(power=power, max_hp_percent=percent, element=element):
            damage = f"{_element(element, name)} damage"
            if power is not None:
                return f"deals {damage} at {power}% of attack to {to}"
            return f"deals {damage} to {to} equal to {percent}% of its maximum HP"
        case LoseHpEffect():
            return f"{to} loses {_hp_amount(effect)}"
        case HealEffect():
            return f"heals {to} by {_hp_amount(effect)}"
        case ReviveEffect():
            return f"revives {to} with {_hp_amount(effect)}"
        case ApplyStatusEffect(status=status, turns=turns, charges=charges):
            how = "" if charges is None else f" with {plural(charges, 'charge')}"
            return f"applies {name('statuses', status)} to {to}{duration(turns)}{how}"
        case RemoveStatusEffect(status=status):
            return f"removes {name('statuses', status)} from {to}"
        case RemoveChargesEffect(status=status, amount=amount):
            charges = plural(amount, "charge")
            return f"removes {charges} of {name('statuses', status)} from {to}"
        case CreateZoneEffect(zone=zone, turns=turns):
            return f"creates {name('zones', zone)} on {to}{duration(turns)}"
        case GainResourceEffect(resource=resource, amount=amount):
            return f"gives {to} {amount} {name('resources', resource)}"
        case LoseResourceEffect(resource=resource, amount=amount):
            return f"takes {amount} {name('resources', resource)} from {to}"
        case SetResourceEffect(resource=resource, value=value):
            return f"sets {_poss(to)} {name('resources', resource)} to {value}"
        case DelayTurnEffect(percent=percent):
            return f"delays the next turn of {to} by {percent}% of a turn"
        case AdvanceTurnEffect(percent=percent):
            return f"brings forward the next turn of {to} by {percent}% of a turn"
        case ExtraTurnEffect():
            return f"gives {to} an extra turn"
        case CancelChargingEffect():
            return f"cancels the actions {to} is charging"
        case ExitEffect(reason=reason):
            return f"makes {to} leave the battle ({reason})"
        case DialogueEffect(lines=lines):
            say = [f'{name("who", line.speaker)} says "{line.text}"' for line in lines]
            return _join(say)
        case UseSkillEffect(skill=skill):
            return f"uses {name('skills', skill)} on {to}"
        case ReduceHitEffect(percent=percent):
            return f"reduces the hit by {percent}%"
        case CancelHitEffect():
            return "cancels the hit"
        case EnterEffect(unit=unit, cell=cell, readiness=readiness):
            where = "" if cell is None else f" at {cell_text(cell)}"
            when = f" with readiness {readiness}" if readiness else ""
            return f"brings {name('unit', unit)} into the battle{where}{when}"
        case SetObjectiveEffect(objective=objective, active=active):
            state = "on" if active else "off"
            return f"turns the objective {name('objectives', objective)} {state}"
        case SetVariableEffect(variable=variable, value=value):
            return f"sets the variable {name('variables', variable)} to {value}"
        case AddVariableEffect(variable=variable, amount=amount):
            target = f"the variable {name('variables', variable)}"
            if amount < 0:
                return f"subtracts {-amount} from {target}"
            return f"adds {amount} to {target}"
        case GiveSkillEffect(skill=skill):
            return f"teaches {to} {name('skills', skill)}"
        case TakeSkillEffect(skill=skill):
            return f"takes {name('skills', skill)} away from {to}"


def _recipient(entry: SkillEffectEntry | ReactionEffectEntry, name: Namer) -> str:
    """Writes whom an entry acts on, empty if it acts on nobody.

    Args:
        entry: The entry of a skill or of a reaction.
        name: How to name the units.

    Returns:
        For a skill, the sides it reaches (`an enemy`, `the user, an ally or an
        enemy`, followed by `that is knocked out` for dead units), `the cells it
        covers` or `the user`. For a reaction, the unit it names, or the cell
        of that unit for a zone.
    """
    if isinstance(entry, ReactionEffectEntry):
        if entry.to is None:
            return ""
        unit = name("who", entry.to)
        return f"the cell of {unit}" if entry.effect.type == "create_zone" else unit
    match entry.to:
        case "cells":
            return "the cells it covers"
        case "user":
            return "the user"
        case "units":
            sides = _join([_RELATIONS_TO_THE_USER[side] for side in entry.sides], "or")
            return sides if entry.alive else f"{sides} that is knocked out"


def _entry_clause(entry: SkillEffectEntry | ReactionEffectEntry, name: Namer) -> str:
    """Writes an entry as a clause: the effect, then its chance and its condition."""
    clause = _effect(entry.effect, _recipient(entry, name), name)
    if entry.chance is not None:
        clause += f" with a {entry.chance}% chance"
    if entry.if_ is not None:
        clause += f" if {describe_condition(entry.if_, name)}"
    return clause


def describe_effect_entry(
    entry: SkillEffectEntry | ReactionEffectEntry, name: Namer
) -> str:
    """Writes one effect of a skill or of a reaction as a sentence.

    Args:
        entry: The effect with its recipients, chance and condition.
        name: How to name what it mentions.

    Returns:
        The sentence: `Deals Fire damage at 250% of attack to an enemy.`
    """
    return _sentence(_entry_clause(entry, name))


def _actor(here: bool, actor: ActorFilter | None, name: Namer) -> str | None:
    """Writes who plays a part in an event, or None if the trigger does not say.

    Args:
        here: Whether the bearer plays the part.
        actor: What the trigger asks of whoever plays it.
        name: How to name the units.

    Returns:
        `it` for the bearer, else the description of the filter.
    """
    if here:
        return "it"
    if actor is None:
        return None
    who = name("unit", actor.unit) if actor.unit is not None else "a unit"
    if actor.team is not None:
        who += f" of the {actor.team} team"
    if actor.relation is not None:
        who += f" that is {_join([_RELATIONS_TO_THE_BEARER[r] for r in actor.relation], 'or')}"
    return who


def _recipients_asked(recipient: ActorFilter | None, name: Namer) -> str:
    """Writes who has to be among the recipients of a skill, to go after `on`.

    Args:
        recipient: What the trigger asks of at least one recipient.
        name: How to name the units.

    Returns:
        The description with a leading space (`" on the bearer itself"`), or an
        empty string if the trigger does not ask.
    """
    if recipient is None:
        return ""
    if recipient.unit is None and recipient.team is None and recipient.relation:
        who = _join([_RELATIONS_TO_THE_BEARER[r] for r in recipient.relation], "or")
    else:
        who = _actor(False, recipient, name)
    return f" on {who}"


def _trigger_line(trigger: TriggerDef, name: Namer) -> str:
    """Writes what a trigger listens to, to go after `when`."""
    event = trigger.event
    subject = _actor(trigger.role == "subject", trigger.subject, name)
    cause = _actor(trigger.role == "cause", trigger.cause, name)
    if event == "hit_dealt":
        cause = "it"
    elif event == "hit_taken":
        subject = "it"
    skill = None if trigger.skill is None else name("skills", trigger.skill)
    fields = {
        "s": subject or "someone",
        "sp": _poss(subject),
        "c": cause or "someone",
        "to": f" to {subject}" if subject else "",
        "by": f" by {cause}" if cause else "",
        "because": f" because of {cause}" if cause else "",
        "from_": f" from {cause}" if cause else "",
        "skill": skill or "a skill",
        "with_skill": f" with {skill}" if skill else "",
        "status": name("statuses", trigger.status) if trigger.status else "a status",
        "resource": (
            name("resources", trigger.resource) if trigger.resource else "a resource"
        ),
        "on": _recipients_asked(trigger.recipient, name),
        "outcome": f" as {trigger.outcome}" if trigger.outcome else "",
    }
    fields["hit"] = f"a hit{fields['by']}{fields['with_skill']}"
    line = _EVENT_LINES[event].format(**fields)
    if trigger.reason is not None:
        line += f' for the reason "{trigger.reason}"'
    return line


def describe_reaction(reaction: ReactionDef, name: Namer) -> str:
    """Writes a reaction as a sentence: when it fires, under which condition, what it does.

    Args:
        reaction: The reaction.
        name: How to name what it mentions.

    Returns:
        The sentence: `When its turn starts, the bearer loses 5% of its maximum
        HP.`
    """
    head = f"When {_trigger_line(reaction.trigger, name)}"
    if reaction.condition is not None:
        head += f", if {describe_condition(reaction.condition, name)}"
    body = _join([_entry_clause(entry, name) for entry in reaction.effects])
    if reaction.limit is not None:
        body += f", {_LIMITS[reaction.limit]}"
    return f"{head}, {body}."


def describe_modifier(modifier: ModifierDef, name: Namer) -> str:
    """Writes a modifier as a sentence.

    Args:
        modifier: The modifier.
        name: How to name what it mentions.

    Returns:
        The sentence: `Outgoing damage ×150% while the bearer's HP is below
        10%.` An `add` modifier is written with its sign (`Attack +10`), and
        its `per` quantity as a factor (`× the bearer's Grade`).
    """
    unit = _stat_unit(modifier.stat)
    label = _stat_words(modifier.stat, name)
    if modifier.op == "mul":
        text = f"{label} ×{modifier.value}%"
    else:
        sign = "+" if modifier.value >= 0 else "-"
        text = f"{label} {sign}{_with_unit(abs(modifier.value), unit)}"
    if modifier.per is not None:
        text += f" × {_quantity(modifier.per, name)[0]}"
    if modifier.if_ is not None:
        text += f" while {describe_condition(modifier.if_, name)}"
    return _sentence(text)


def _cost_text(cost: Cost, name: Namer) -> str:
    """Writes the amount of a cost: `2 AP`."""
    return f"{cost.amount} {name('resources', cost.resource)}"


def describe_cost(cost: Cost, name: Namer) -> str:
    """Writes a cost of a skill as a sentence: `Spends 2 AP.`"""
    return f"Spends {_cost_text(cost, name)}."


def describe_objective(objective: ObjectiveDef, name: Namer) -> str:
    """Writes an objective as a sentence.

    Args:
        objective: The objective.
        name: How to name what its condition mentions.

    Returns:
        The sentence: `Victory when Boss is knocked out.` An objective that
        does not count from the start says so: `, once it is turned on`.
    """
    once = "" if objective.active else ", once it is turned on"
    condition = describe_condition(objective.condition, name)
    return _sentence(f"{objective.result} when {condition}{once}")


def _amounts(maximum: int | None, start: int | None, per_turn: int | None) -> list[str]:
    """Writes the amounts of a resource that are given: up to, starts at, each turn."""
    parts = []
    if maximum is not None:
        parts.append(f"up to {maximum}")
    if start is not None:
        parts.append(f"starts at {start}")
    if per_turn is not None:
        parts.append(f"+{per_turn} each turn")
    return parts


def _resource_patch(resource: str, patch: ResourcePatch, name: Namer) -> str:
    """Writes the resource of a unit with the amounts it changes: `AP (starts at 5)`."""
    amounts = _amounts(patch.max, patch.start, patch.per_turn)
    label = name("resources", resource)
    return f"{label} ({', '.join(amounts)})" if amounts else label


def _stat_phrases(stats: Stats | StatsPatch, name: Namer) -> list[str]:
    """Writes the statistics that were written down: `max HP 60`, `jump 2 cells`."""
    phrases = [
        f"{_stat_words(stat, name)} {_with_unit(getattr(stats, stat), unit_of(stat))}"
        for stat in BASE_STATS
        if stat in stats.model_fields_set and getattr(stats, stat) is not None
    ]
    phrases += [
        f"{_stat_words(f'resistance.{element}', name)} {value}%"
        for element, value in (stats.resistances or {}).items()
    ]
    return phrases


def _loadout(
    skills: Sequence[str] | None,
    passives: Sequence[str] | None,
    resources: Mapping[str, ResourcePatch],
    name: Namer,
) -> list[str]:
    """Writes what a unit has: `the skills Attack and Fireball`, passives, resources."""
    parts = []
    for noun, kind, ids in (
        ("skill", "skills", skills),
        ("passive", "passives", passives),
    ):
        if ids:
            names = _join([name(kind, id) for id in ids])
            parts.append(f"the {noun}{'' if len(ids) == 1 else 's'} {names}")
    if resources:
        phrases = [_resource_patch(id, patch, name) for id, patch in resources.items()]
        parts.append(
            f"the {'resource' if len(phrases) == 1 else 'resources'} {_join(phrases)}"
        )
    return parts


def describe_unit(unit: ScenarioUnit, name: Namer) -> str:
    """Writes a unit of a scenario, or of its reserve, as a sentence.

    Args:
        unit: The unit.
        name: How to name the model and what it has.

    Returns:
        The sentence, with whatever the unit gives of its own: `Hero is a unit
        of the player team, at (0, 0), with max HP 100 and attack 10, with the
        skill Heavy Blow.` A unit is called by its name, its model's name or
        its id.
    """
    kind = "a boss" if unit.boss else "a unit"
    parts = [f"{_unit_label(unit, name)} is {kind} of the {unit.team} team"]
    if unit.unit is not None and unit.name:
        parts.append(f"based on {name('units', unit.unit)}")
    if unit.position is not None:
        parts.append(f"at {cell_text(unit.position)}")
    if unit.facing is not None:
        parts.append(f"facing {unit.facing}")
    if unit.hp is not None:
        parts.append(f"starting with {unit.hp} HP")
    if unit.readiness:
        parts.append(f"starting with readiness {unit.readiness}")
    if unit.stats is not None and (phrases := _stat_phrases(unit.stats, name)):
        parts.append(f"with {_join(phrases)}")
    if loadout := _loadout(unit.skills, unit.passives, unit.resources, name):
        parts.append(f"with {_join(loadout)}")
    return f"{', '.join(parts)}."


def _counts(modifiers: Sequence[object], reactions: Sequence[object]) -> str:
    """Counts what a status or a passive is made of: `1 modifier and 2 reactions`."""
    return _join(
        [
            plural(len(items), noun)
            for noun, items in (("modifier", modifiers), ("reaction", reactions))
            if items
        ]
    )


def _skill_summary(skill: SkillDef, name: Namer) -> str:
    """Summarizes a skill: what it does and how far, then what else sets it apart."""
    clauses = [_entry_clause(entry, name) for entry in skill.effects]
    effects = _join(clauses)
    if skill.max_distance:
        reach = f"within {plural(skill.max_distance, 'cell')}"
        effects += f", {reach}" if len(clauses) > 1 else f" {reach}"
    extras = []
    if skill.costs:
        extras.append(f"costs {_join([_cost_text(c, name) for c in skill.costs])}")
    if skill.free:
        extras.append("does not use up the action of the turn")
    if skill.charge_speed is not None:
        extras.append(f"charges at speed {skill.charge_speed} before it resolves")
    area = skill.area
    match area.shape:
        case "ball":
            extras.append(
                f"covers the cells within {plural(area.radius, 'cell')} of the aimed one"
            )
        case "cross":
            extras.append(
                f"covers a cross reaching {plural(area.radius, 'cell')} from the aimed one"
            )
        case "all":
            extras.append("covers the whole battle")
    if area.vertical is not None:
        extras.append(
            f"covers only cells within {plural(area.vertical, 'level')} of elevation "
            "of the aimed one"
        )
    if skill.vertical_range is not None:
        extras.append(
            f"aims only at cells within {plural(skill.vertical_range, 'level')} of "
            "elevation of the user"
        )
    text = _sentence(effects)
    return f"{text} It {_join(extras)}." if extras else text


def _status_summary(status: StatusDef) -> str:
    """Summarizes a status: what it is made of, then its special rules."""
    extras = []
    if status.skips_turn:
        extras.append("skips the turns of whoever has it")
    if status.charges is not None:
        extras.append(f"piles up to {plural(status.charges, 'charge')}")
    if status.group is not None:
        extras.append(f'takes away the other statuses of the group "{status.group}"')
    counts = _counts(status.modifiers, status.reactions)
    if counts:
        text = f"a temporary condition with {counts}"
    elif extras:
        text = "a temporary condition"
    else:
        text = "a temporary condition that does nothing by itself"
    return (
        f"{_sentence(text)} {_sentence(_join(extras))}" if extras else _sentence(text)
    )


def _unit_model_summary(unit: UnitDef, name: Namer) -> str:
    """Summarizes a unit model: its statistics, then what it has."""
    text = _sentence(f"a unit with {_join(_stat_phrases(unit.stats, name))}")
    has = _loadout(unit.skills, unit.passives, unit.resources, name)
    return f"{text} It has {_join(has)}." if has else text


def _scenario_summary(scenario: ScenarioDef) -> str:
    """Summarizes a scenario: the board and the units, then what else it holds."""
    board = scenario.board
    where = (
        "without a grid"
        if board is None
        else f"on a {board.width} by {board.height} board"
    )
    text = _sentence(
        f"a battle {where} with {plural(len(scenario.units), 'unit')} that ends in "
        f"a draw after {plural(scenario.turn_limit, 'turn')}"
    )
    parts = [
        plural(len(items), noun) + suffix
        for noun, suffix, items in (
            ("unit", " in reserve", scenario.reserve),
            ("objective", "", scenario.objectives),
            ("variable", "", scenario.variables),
            ("direction reaction", "", scenario.direction),
        )
        if items
    ]
    return f"{text} It also has {_join(parts)}." if parts else text


def summarize(definition: ContentDef, name: Namer) -> str:
    """Summarizes a content in one or two sentences.

    Args:
        definition: A content of any of the eight kinds.
        name: How to name what it mentions.

    Returns:
        What the content is and does, as a person would say it: the effects and
        reach of a skill, the amounts of a resource, the makeup of a status.

    Raises:
        TypeError: If the definition is not one of the eight kinds.
    """
    match definition:
        case ElementDef():
            return "A kind of damage that units can resist or be weak to."
        case ResourceDef():
            amounts = _amounts(
                definition.max, definition.start, definition.per_turn or None
            )
            text = _sentence(", ".join(amounts))
            return f"{text} Every unit has it." if definition.all_units else text
        case StatusDef():
            return _status_summary(definition)
        case PassiveDef():
            counts = _counts(definition.modifiers, definition.reactions)
            return _sentence(
                f"a permanent trait with {counts}"
                if counts
                else "a permanent trait that does nothing by itself"
            )
        case SkillDef():
            return _skill_summary(definition, name)
        case ZoneDef():
            cost = plural(definition.move_cost, "movement point")
            text = f"Stepping into it costs {cost}."
            reactions = definition.reactions
            if reactions:
                text += f" It has {plural(len(reactions), 'reaction')}."
            return text
        case UnitDef():
            return _unit_model_summary(definition, name)
        case ScenarioDef():
            return _scenario_summary(definition)
        case _:
            raise TypeError(f"not a content: {definition!r}")


_ITEM_SENTENCES: dict[type, Callable[[Any, Namer], str]] = {
    SkillEffectEntry: describe_effect_entry,
    ReactionEffectEntry: describe_effect_entry,
    Cost: describe_cost,
    ModifierDef: describe_modifier,
    ReactionDef: describe_reaction,
    ScenarioUnit: describe_unit,
    ObjectiveDef: describe_objective,
}
"""The function that writes the sentence of each type of entry of `ENTRY_LISTS`."""


def describe_entries(
    kind: str, data: Mapping[str, object], name: Namer
) -> dict[str, str | None]:
    """Writes a sentence for each entry of the lists of a content as written.

    Each entry is validated on its own, the way a file is loaded (strictly),
    so an editor can show a sentence beside every entry that is right even
    when the rest of the content is not.

    Args:
        kind: A kind of content, a key of `ENTRY_LISTS`.
        data: The content as in the file, possibly invalid or incomplete.
        name: How to name what the entries mention.

    Returns:
        The sentence of each entry, by its path (`effects[0]`, `units[2]`); None
        for an entry that does not validate. A list that is missing, or is not
        a list, has no entries.
    """
    sentences: dict[str, str | None] = {}
    for field in ENTRY_LISTS[kind]:
        entries = data.get(field)
        if not isinstance(entries, list):
            continue
        model = get_args(KINDS[kind].model_fields[field].annotation)[0]
        for index, entry in enumerate(entries):
            try:
                item = model.model_validate_json(json.dumps(entry), strict=True)
            except ValueError, TypeError, RecursionError:
                sentences[f"{field}[{index}]"] = None
            else:
                sentences[f"{field}[{index}]"] = _ITEM_SENTENCES[model](item, name)
    return sentences
