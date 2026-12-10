"""One-line English descriptions of engine data, shared by the CLI and the GUI.

The texts are built from the data only, so they stay true when skills or
scenarios change. Nothing here depends on an interface.
"""

from dataclasses import asdict
from typing import assert_never

from src.sim.elements import Element
from src.sim.events import (
    APGainedEvent,
    APSpentEvent,
    BattleEndedEvent,
    DamagedEvent,
    Event,
    HealedEvent,
    HpCappedEvent,
    HpLostEvent,
    KOEvent,
    MovedEvent,
    ReactionFiredEvent,
    StatusAppliedEvent,
    StatusRemovedEvent,
    TurnEndedEvent,
    TurnStartedEvent,
    ZoneCreatedEvent,
    ZoneRemovedEvent,
)
from src.sim.skills import (
    ApplyStatusDef,
    AreaShape,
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
from src.sim.state import BattleOutcome
from src.sim.statuses import Status, Trigger
from src.sim.unit import Team
from src.sim.zones import Zone

TEAM_NAMES = {Team.PLAYER: "Player", Team.OPPONENT: "Opponent"}
"""Display name of each team."""

_SIDE_TEXTS = {
    Relation.SELF | Relation.ALLY | Relation.ENEMY: "any unit",
    Relation.ALLY | Relation.ENEMY: "any other unit",
}
"""Names of the side combinations that read better as a whole."""

_SIDE_PARTS = {
    Relation.ALLY: "an ally",
    Relation.ENEMY: "an enemy",
    Relation.SELF: "self",
}
"""Name of each relation in a skill description, in the order they are joined."""


def describe_side(side: Relation) -> str:
    """Name the units a side selects, such as "an ally or self".

    Args:
        side: One relation or a combination of them.

    Returns:
        A name for the whole combination when there is one, otherwise the
        names of its relations joined by "or".
    """
    if side in _SIDE_TEXTS:
        return _SIDE_TEXTS[side]
    return " or ".join(text for member, text in _SIDE_PARTS.items() if member in side)


def team_name(team: Team) -> str:
    """Return the display name of a team.

    Args:
        team: The team.

    Returns:
        The display name.
    """
    return TEAM_NAMES[team]


def describe_outcome(outcome: BattleOutcome) -> str:
    """Describe how a battle ended.

    Args:
        outcome: The outcome of the battle.

    Returns:
        A sentence naming the winning team, or announcing a draw.
    """
    if outcome.winner is None:
        return "Draw: both teams are defeated."
    return f"{team_name(outcome.winner)} wins."


def _source(unit_id: str | None) -> str:
    """Name who caused an event: a unit ID, or "The terrain" without a source."""
    return "The terrain" if unit_id is None else unit_id


def _damage_word(element: Element) -> str:
    """Name a kind of damage: "damage", or "fire damage" for an element."""
    return "damage" if element == Element.PHYSICAL else f"{element} damage"


def describe_event(event: Event) -> str:
    """Describe an event in one sentence.

    Args:
        event: The event.

    Returns:
        The sentence; events without a dedicated text are shown with their
        class name and fields.
    """
    match event:
        case MovedEvent(unit_id=uid, origin=a, destination=b):
            return f"{uid}: ({a.x}, {a.y}) → ({b.x}, {b.y})."
        case DamagedEvent(
            source_id=uid,
            target_id=target,
            damage=damage,
            remaining_hp=hp,
            element=element,
            result=result,
        ):
            critical = "critical " if result.is_critical else ""
            return (
                f"{_source(uid)} deals {damage} {critical}{_damage_word(element)}"
                f" to {target}. HP left: {hp}."
            )
        case HealedEvent(
            source_id=uid, target_id=target, amount_healed=healed, remaining_hp=hp
        ):
            return f"{_source(uid)} heals {target} for {healed} HP. HP now: {hp}."
        case HpLostEvent(
            source_id=uid, target_id=target, hp_lost=lost, remaining_hp=hp
        ):
            cause = "" if uid == target else f" to {_source(uid)}"
            return f"{target} loses {lost} HP{cause}. HP left: {hp}."
        case HpCappedEvent(unit_id=uid, hp_lost=lost, remaining_hp=hp):
            return f"{uid} loses {lost} HP to a lower max HP. HP now: {hp}."
        case APSpentEvent(unit_id=uid, amount=amount, remaining_ap=ap):
            return f"{uid} spends {amount} AP. AP left: {ap}."
        case APGainedEvent(unit_id=uid, amount=amount, remaining_ap=ap):
            return f"{uid} gains {amount} AP. AP now: {ap}."
        case KOEvent(unit_id=uid):
            return f"{uid} is knocked out. The body stays on the grid."
        case TurnEndedEvent(unit_id=uid):
            return f"{uid} ends the turn."
        case TurnStartedEvent(unit_id=uid):
            return f"{uid}'s turn starts."
        case ReactionFiredEvent(unit_id=uid, passive_id=passive):
            return f"{passive} of {uid} triggers."
        case StatusAppliedEvent(source_id=uid, target_id=target, status_id=status):
            return f"{_source(uid)} applies {status} to {target}."
        case StatusRemovedEvent(unit_id=uid, status_id=status, reason=reason):
            return f"{status} on {uid} is {reason.value}."
        case ZoneCreatedEvent(
            cell=cell, zone_id=zone, source_id=uid, replaced_id=replaced
        ):
            replacing = f", replacing {replaced}" if replaced else ""
            return f"{_source(uid)} creates {zone} at ({cell.x}, {cell.y}){replacing}."
        case ZoneRemovedEvent(cell=cell, zone_id=zone):
            return f"{zone} at ({cell.x}, {cell.y}) runs out."
        case BattleEndedEvent(winner=winner):
            return f"Battle over. {describe_outcome(BattleOutcome(winner=winner))}"
        case _:
            return f"{type(event).__name__}: {asdict(event)}"


_TRIGGER_TEXTS = {
    Trigger.HIT_RECEIVED: "until hit",
    Trigger.HIT_DEALT: "until it hits",
}
"""How each consumption trigger is named in a status description."""


def describe_status(status: Status) -> str:
    """Describe a status on a unit: name, how long it lasts, who applied it.

    Args:
        status: The status.

    Returns:
        A line such as "Poison · 2 turns left · from paperino"; the source is
        left out when the status has none.
    """
    parts = [status.definition.name]
    if status.remaining_turns is not None:
        turns = status.remaining_turns
        parts.append(f"{turns} turn{'s' if turns != 1 else ''} left")
    if status.definition.consumed_by is not None:
        parts.append(_TRIGGER_TEXTS[status.definition.consumed_by])
    if status.source_id is not None:
        parts.append(f"from {status.source_id}")
    return " · ".join(parts)


def describe_zone(zone: Zone) -> str:
    """Describe a zone on the board in a few words.

    Args:
        zone: The zone.

    Returns:
        Its name with the turns left, such as "Fire · 2 turns", or the name
        alone for a zone without a turn limit.
    """
    if zone.remaining_turns is None:
        return zone.definition.name
    turns = zone.remaining_turns
    return f"{zone.definition.name} · {turns} turn{'s' if turns != 1 else ''}"


def describe_effect(effect: EffectDef) -> str:
    """Describe what one effect does in a few words, whoever receives it.

    Args:
        effect: The effect definition.

    Returns:
        A short phrase such as "fire damage 150% of attack"; effects without
        a dedicated text are shown with their class name and fields.
    """
    return _effect_text(effect)


def describe_recipients(on: Recipients) -> str:
    """Name who receives an effect of a skill, such as "an enemy" or "user".

    Args:
        on: The recipients of the effect.

    Returns:
        The units its filter selects, with ", KO included" when it keeps
        knocked out units; "user" for the skill's user; "cells" for the cells
        of the area.
    """
    match on:
        case UnitsInArea(side=side, requires_alive=requires_alive):
            text = describe_side(side)
            return text if requires_alive else f"{text}, KO included"
        case SkillUser():
            return "user"
        case CellsInArea():
            return "cells"
        case _:
            assert_never(on)


def describe_skill_effect(skill_effect: SkillEffect) -> str:
    """Describe one effect of a skill with its recipients.

    Args:
        skill_effect: The effect and its recipients.

    Returns:
        A phrase such as "an enemy: fire damage 150% of attack".
    """
    on = describe_recipients(skill_effect.on)
    return f"{on}: {describe_effect(skill_effect.effect)}"


def _duration(turns: int | None) -> str:
    """Describe a duration as a suffix: " for 2 turns", or "" for no limit."""
    if turns is None:
        return ""
    return f" for {turns} turn{'s' if turns != 1 else ''}"


def _effect_text(effect: EffectDef) -> str:
    """Describe what an effect does, whoever it goes to; see describe_effect."""
    match effect:
        case DamageDef(power=power, element=element):
            return f"{_damage_word(element)} {power}% of attack"
        case MaxHpDamageDef(max_hp_percent=percent, element=element):
            return f"{_damage_word(element)} {percent}% of max HP"
        case HealDef(max_hp_percent=percent):
            return f"heals {percent}% of max HP"
        case LoseHpDef(max_hp_percent=percent):
            return f"loses {percent}% of max HP"
        case ApplyStatusDef(status_id=status_id, turns=turns):
            return f"applies {status_id}{_duration(turns)}"
        case RemoveStatusDef(status_id=status_id):
            return f"removes {status_id}"
        case GainAPDef(amount=amount):
            return f"gives {amount} AP"
        case CreateZoneDef(zone_id=zone_id, turns=turns):
            return f"creates {zone_id} on the area{_duration(turns)}"
        case _:
            return f"{type(effect).__name__}: {asdict(effect)}"


def describe_skill(skill: SkillDef) -> str:
    """Describe a skill in one line: name, ID, range, area and effects.

    Args:
        skill: The skill definition.

    Returns:
        A line such as "Attack (attack): within 1 · an enemy: damage 2% of
        attack"; a skill aimed only at its user's cell reads "own cell"; an
        area skill adds its shape, as in "within 4, ball of radius 1 around
        the aimed cell"; a skill with a cost ends with it, as in "costs 3 AP".
    """
    reach = f"within {skill.max_distance}" if skill.max_distance else "own cell"
    area = skill.area
    if area.shape != AreaShape.POINT:
        reach += f", {area.shape} of radius {area.radius} around the aimed cell"
    parts = [reach, *(describe_skill_effect(effect) for effect in skill.effects)]
    if skill.cost_ap:
        parts.append(f"costs {skill.cost_ap} AP")
    return f"{skill.name} ({skill.id}): {' · '.join(parts)}"
