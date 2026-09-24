from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.state import BattleState, TurnState
from src.sim.timeline import get_delta_time, next_unit_id


@dataclass(frozen=True, kw_only=True)
class Effect(ABC):
    @abstractmethod
    def apply(self, state: BattleState) -> list[Effect]: ...


@dataclass(frozen=True, kw_only=True)
class MoveEffect(Effect):
    unit_id: str
    destination: BoardPosition

    def apply(self, state: BattleState) -> list[Effect]:
        state.get_unit_from_id(self.unit_id).position = self.destination
        return []


@dataclass(frozen=True, kw_only=True)
class DamageEffect(Effect):
    unit_id: str
    target_id: str
    damage: int

    def apply(self, state: BattleState) -> list[Effect]:
        target_unit = state.get_unit_from_id(self.target_id)
        target_unit.current_hp = max(0, target_unit.current_hp - self.damage)
        if target_unit.current_hp == 0:
            return [KOEffect(unit_id=self.target_id)]
        return []


@dataclass(frozen=True, kw_only=True)
class KOEffect(Effect):
    unit_id: str

    def apply(self, state: BattleState) -> list[Effect]:
        state.next_action_time.pop(self.unit_id, None)
        return []


@dataclass(frozen=True, kw_only=True)
class SpendMoveEffect(Effect):
    unit_id: str

    def apply(self, state: BattleState) -> list[Effect]:
        state.turn_state.has_moved = True
        return []


@dataclass(frozen=True, kw_only=True)
class SpendActionEffect(Effect):
    unit_id: str

    def apply(self, state: BattleState) -> list[Effect]:
        state.turn_state.has_acted = True
        return []


@dataclass(frozen=True, kw_only=True)
class EndTurnEffect(Effect):
    unit_id: str

    def apply(self, state: BattleState) -> list[Effect]:
        unit = state.get_unit_from_id(self.unit_id)
        state.next_action_time[self.unit_id] += get_delta_time(unit)
        state.turn_state = TurnState(unit_id=next_unit_id(state))
        return []
