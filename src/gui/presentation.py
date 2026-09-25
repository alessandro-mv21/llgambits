"""Display names, colors and texts for the GUI; no widgets."""

from dataclasses import asdict
from typing import Any

from src.gui.session import CommandRecord
from src.sim.commands import (
    AttackCommand,
    EndTurnCommand,
    MoveCommand,
    UseSkillCommand,
)
from src.sim.events import (
    DamagedEvent,
    Event,
    HealedEvent,
    KOEvent,
    MovedEvent,
    TurnEndedEvent,
)
from src.sim.unit import BattleUnit

UNIT_COLORS = {
    "pippo": "#70deb1",
    "pluto": "#69c8d6",
    "paperino": "#f3cc70",
    "paperina": "#f1a081",
}
"""Display color of each unit of the 2v2 scenario, by unit ID."""

TEAM_NAMES = {
    "pippo_pluto": "Pippo & Pluto",
    "paperino_paperina": "Paperino & Paperina",
}
"""Display name of each team of the 2v2 scenario, by team ID."""


def unit_color(unit: BattleUnit) -> str:
    """Return the display color of a unit.

    Args:
        unit: The unit.

    Returns:
        A CSS hex color; units without an assigned color get a neutral one.
    """
    return UNIT_COLORS.get(unit.id, "#c5d1cb")


def team_name(team: str) -> str:
    """Return the display name of a team.

    Args:
        team: The team identifier.

    Returns:
        The display name, or the identifier itself when none is defined.
    """
    return TEAM_NAMES.get(team, team)


def describe_event(event: Event) -> str:
    """Describe an event in one Italian sentence for the command log.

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
            source_id=uid, target_id=target, damage=damage, remaining_hp=hp
        ):
            return f"{uid} infligge {damage} danni a {target}. HP rimasti: {hp}."
        case HealedEvent(
            source_id=uid, target_id=target, amount_healed=healed, remaining_hp=hp
        ):
            return f"{uid} cura {target} di {healed} HP. HP attuali: {hp}."
        case KOEvent(unit_id=uid):
            return f"{uid} va KO. Il corpo resta sulla griglia."
        case TurnEndedEvent(unit_id=uid):
            return f"{uid} termina il turno."
        case _:
            return f"{type(event).__name__}: {asdict(event)}"


def describe_command(record: CommandRecord) -> str:
    """Build the heading of a command in the log.

    Args:
        record: The executed command.

    Returns:
        Number, command name, actor and timeline tick.
    """
    match record.command:
        case MoveCommand():
            name = "Movimento"
        case AttackCommand():
            name = "Attacco"
        case EndTurnCommand():
            name = "Fine turno"
        case UseSkillCommand(skill_id=skill_id):
            name = f"Abilità {skill_id}"
        case _:
            name = type(record.command).__name__
    return f"#{record.number:03} · {name} · {record.command.actor_id} · t {record.time}"


def record_to_json(record: CommandRecord) -> dict[str, Any]:
    """Convert an executed command to JSON-serializable data.

    Args:
        record: The executed command.

    Returns:
        Number, time, the command and its events; command and events include
        their class name under "type".
    """
    return {
        "number": record.number,
        "time": record.time,
        "command": {"type": type(record.command).__name__, **asdict(record.command)},
        "events": [
            {"type": type(event).__name__, **asdict(event)} for event in record.events
        ],
    }


SIDE_LABELS = {
    "enemy": "Nemici",
    "ally_or_self": "Alleati, sé incluso",
    "self": "Solo sé",
    "any": "Chiunque",
}
"""Display name of each targeting side of the skill format, by format value."""

EFFECT_FORMS: dict[str, tuple[str, dict[str, tuple[str, int]]]] = {
    "damage": ("Danno", {"amount": ("Danni", 1)}),
    "heal": ("Cura", {"max_hp_percent": ("% degli HP massimi", 25)}),
}
"""Editor form of each effect type of the skill format.

For each "type": its display name and, for each integer parameter, its label
and the value of a new effect.
"""
