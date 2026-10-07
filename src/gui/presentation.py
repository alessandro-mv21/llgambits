"""Display names, colors and texts for the GUI; no widgets."""

import zlib
from dataclasses import asdict
from typing import Any

from src.gui.session import CommandRecord
from src.sim.commands import (
    EndTurnCommand,
    MoveCommand,
    UseSkillCommand,
)
from src.sim.elements import Element
from src.sim.modifiers import Stat
from src.sim.unit import BattleUnit

UNIT_COLORS = {
    "pippo": "#70deb1",
    "pluto": "#69c8d6",
    "paperino": "#f3cc70",
    "paperina": "#f1a081",
}
"""Display color of each unit of the 2v2 scenario, by unit ID."""

FALLBACK_COLORS = ("#9fc5f8", "#d7a8f0", "#f7e08a", "#8fe3d0", "#f4a6b8", "#b8d98f")
"""Colors of units without an entry in UNIT_COLORS."""


ZONE_COLORS = ("#e0784a", "#7aa6e8", "#9bc46a", "#c58be0", "#e3c55a", "#5fc7b8")
"""Tints of the zones on the board, chosen from the zone ID."""


def zone_color(zone_id: str) -> str:
    """Return the display tint of a zone.

    Args:
        zone_id: ID of the zone definition.

    Returns:
        One of ZONE_COLORS, chosen from the ID, the same on every run.
    """
    return ZONE_COLORS[zlib.crc32(zone_id.encode()) % len(ZONE_COLORS)]


def unit_color(unit: BattleUnit) -> str:
    """Return the display color of a unit.

    Args:
        unit: The unit.

    Returns:
        A CSS hex color: the assigned one, or one of FALLBACK_COLORS chosen
        from the unit's id, the same on every run.
    """
    if unit.id in UNIT_COLORS:
        return UNIT_COLORS[unit.id]
    return FALLBACK_COLORS[zlib.crc32(unit.id.encode()) % len(FALLBACK_COLORS)]


def max_hp_text(unit: BattleUnit) -> str:
    """Return a unit's effective max HP, marked when a status changes it.

    Args:
        unit: The unit.

    Returns:
        The number, followed by "↑" when above the base max HP and "↓" when
        below it.
    """
    effective = unit.stat(Stat.MAX_HP)
    base = unit.base_stats.max_hp
    mark = "↑" if effective > base else "↓" if effective < base else ""
    return f"{effective}{mark}"


def describe_command(record: CommandRecord) -> str:
    """Build the heading of a command in the log.

    Args:
        record: The executed command.

    Returns:
        Number, command name (with the aimed cell for a skill), actor and
        timeline tick.
    """
    match record.command:
        case MoveCommand(path=path) if path:
            name = f"Move to ({path[-1].x}, {path[-1].y})"
        case MoveCommand():
            name = "Move"
        case EndTurnCommand():
            name = "End turn"
        case UseSkillCommand(skill_id=skill_id, target_position=cell):
            name = f"Skill {skill_id} at ({cell.x}, {cell.y})"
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
    "self": "Self",
    "ally": "Allies",
    "enemy": "Enemies",
}
"""Display name of each relation a targeting side can include, by format value,
in the order of the format."""

AREA_SHAPE_LABELS = {
    "point": "Aimed cell only",
    "ball": "Diamond (ball)",
    "cross": "Cross",
}
"""Display name of each area shape of the skill format, by format value."""

EFFECT_FORMS: dict[str, tuple[str, dict[str, tuple[str, int | str]]]] = {
    "damage": (
        "Damage",
        {"power": ("% of attack", 100), "element": ("Element", "physical")},
    ),
    "max_hp_damage": (
        "Damage by max HP",
        {
            "max_hp_percent": ("% of target max HP", 10),
            "element": ("Element", "physical"),
        },
    ),
    "heal": ("Heal", {"max_hp_percent": ("% of max HP", 25)}),
    "lose_hp": ("Lose HP (not damage)", {"max_hp_percent": ("% of max HP", 10)}),
    "apply_status": ("Apply status", {"status_id": ("Status", "")}),
    "remove_status": ("Remove status", {"status_id": ("Status", "")}),
    "gain_ap": ("Gain AP", {"amount": ("AP", 1)}),
    "create_zone": ("Create zone (each cell of the area)", {"zone_id": ("Zone", "")}),
}
"""Editor form of each effect type of the skill format.

For each "type": its display name and, for each parameter, its label and the
value of a new effect. Integer parameters get a number input; "status_id"
and "zone_id" get a choice among the statuses or zones of the catalog;
"element" gets a choice among ELEMENT_LABELS.
"""

ELEMENT_LABELS = {element.value: element.value.capitalize() for element in Element}
"""Display name of each damage element of the skill format, by format value."""

RECIPIENT_LABELS = {"targets": "Targets", "self": "Self (user)"}
"""Display name of each recipient of a skill effect, by format value."""

CELL_EFFECT_TYPES = frozenset({"create_zone"})
"""Effect types that act on the cells of a skill's area; only skills have them."""

MODIFIER_OPS = {"add": "+ add", "multiply": "× multiply %"}
"""Display name of each modifier operation of the status format."""

TRIGGER_LABELS = {
    "": "Never",
    "hit_received": "Next direct hit received",
    "hit_dealt": "Next direct hit dealt",
}
"""Display name of each consumed_by value of the status format; "" is none."""
