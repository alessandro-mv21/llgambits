"""Labels and debug formatting; no widgets and no gameplay decisions."""

from dataclasses import asdict
from typing import Any

from src.gui.session import ActionRecord
from src.sim.actions import AttackAction, EndTurnAction, MoveAction
from src.sim.events import DamagedEvent, Event, KOEvent, MovedEvent, TurnEndedEvent
from src.sim.unit import BattleUnit

UNIT_COLORS = {
    "pippo": "#70deb1",
    "pluto": "#69c8d6",
    "paperino": "#f3cc70",
    "paperina": "#f1a081",
}
TEAM_NAMES = {
    "pippo_pluto": "Pippo & Pluto",
    "paperino_paperina": "Paperino & Paperina",
}


def unit_color(unit: BattleUnit) -> str:
    return UNIT_COLORS.get(unit.id, "#c5d1cb")


def team_name(team: str) -> str:
    return TEAM_NAMES.get(team, team)


def describe_event(event: Event) -> str:
    match event:
        case MovedEvent(unit_id=uid, origin=a, destination=b):
            return f"{uid}: ({a.x}, {a.y}) → ({b.x}, {b.y})."
        case DamagedEvent(
            unit_id=uid, target_id=target, damage=damage, remaining_hp=hp
        ):
            return f"{uid} infligge {damage} danni a {target}. HP rimasti: {hp}."
        case KOEvent(unit_id=uid):
            return f"{uid} va KO. Il corpo resta sulla griglia."
        case TurnEndedEvent(unit_id=uid):
            return f"{uid} termina il turno."
        case _:
            return f"{type(event).__name__}: {asdict(event)}"


def describe_action(record: ActionRecord) -> str:
    match record.action:
        case MoveAction():
            name = "Movimento"
        case AttackAction():
            name = "Attacco"
        case EndTurnAction():
            name = "Fine turno"
        case _:
            name = type(record.action).__name__
    return f"#{record.number:03} · {name} · {record.action.actor_id} · t {record.time}"


def record_data(record: ActionRecord) -> dict[str, Any]:
    return {
        "number": record.number,
        "time": record.time,
        "action": {"type": type(record.action).__name__, **asdict(record.action)},
        "events": [
            {"type": type(event).__name__, **asdict(event)} for event in record.events
        ],
    }
