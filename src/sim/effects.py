from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.state import BattleState
from src.sim.timeline import get_delta_time, next_unit_id


@dataclass(frozen=True, kw_only=True)
class Effect(ABC):
    @abstractmethod
    def apply(self, state: BattleState) -> None: ...


@dataclass(frozen=True, kw_only=True)
class MoveEffect(Effect):
    unit_id: str
    destination: BoardPosition

    def apply(self, state: BattleState) -> None:
        state.get_unit_from_id(self.unit_id).position = self.destination
        state.has_moved = True


@dataclass(frozen=True, kw_only=True)
class EndTurnEffect(Effect):
    unit_id: str

    def apply(self, state: BattleState) -> None:
        unit = state.get_unit_from_id(self.unit_id)
        state.next_action_time[self.unit_id] += get_delta_time(unit)
        state.current_unit_id = next_unit_id(state)
        state.has_moved = False
