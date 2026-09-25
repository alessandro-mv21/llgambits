from abc import ABC
from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.damage import DamageResult


@dataclass(frozen=True, kw_only=True)
class Event(ABC):
    unit_id: str


@dataclass(frozen=True, kw_only=True)
class MovedEvent(Event):
    origin: BoardPosition
    destination: BoardPosition


@dataclass(frozen=True, kw_only=True)
class DamagedEvent(Event):
    target_id: str
    damage: int  # HP actually lost, after clamping at zero
    remaining_hp: int
    result: DamageResult  # how the amount was computed, before clamping


@dataclass(frozen=True, kw_only=True)
class KOEvent(Event):
    pass


@dataclass(frozen=True, kw_only=True)
class TurnEndedEvent(Event):
    pass
