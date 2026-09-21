from abc import ABC, abstractmethod
from dataclasses import dataclass, replace

from src.sim.board import BoardPosition
from src.sim.state import BattleState


@dataclass(frozen=True, kw_only=True)
class Effect(ABC):
    @abstractmethod
    def apply(self, state: BattleState) -> None: ...


@dataclass(frozen=True, kw_only=True)
class MoveEffect(Effect):
    unit_id: str
    destination: BoardPosition

    def apply(self, state: BattleState) -> None:
        unit = state.get_unit_from_id(self.unit_id)
        state.units[self.unit_id] = replace(unit, position=self.destination)
