"""Events: observable facts produced while effects are applied.

Events only report what happened, for interfaces and logs; the engine never
reads them back to change the state.
"""

from abc import ABC
from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.damage import DamageResult


@dataclass(frozen=True, kw_only=True)
class Event(ABC):
    """Base class of every event.

    Attributes:
        unit_id: ID of the unit the event is about; for damage, the unit
            dealing it.
    """

    unit_id: str


@dataclass(frozen=True, kw_only=True)
class MovedEvent(Event):
    """A unit changed cell.

    Attributes:
        origin: The cell the unit left.
        destination: The cell the unit now occupies.
    """

    origin: BoardPosition
    destination: BoardPosition


@dataclass(frozen=True, kw_only=True)
class DamagedEvent(Event):
    """A unit lost hit points to another unit.

    Attributes:
        target_id: ID of the unit that was hit.
        damage: HP actually lost; lower than result.final when the target had
            fewer HP left.
        remaining_hp: The target's HP after the hit.
        result: How the damage amount was computed.
    """

    target_id: str
    damage: int
    remaining_hp: int
    result: DamageResult


@dataclass(frozen=True, kw_only=True)
class KOEvent(Event):
    """A unit was knocked out and removed from the turn order."""


@dataclass(frozen=True, kw_only=True)
class TurnEndedEvent(Event):
    """A unit ended its turn."""
