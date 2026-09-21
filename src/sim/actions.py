from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.sim.board import BoardPosition, distance
from src.sim.effects import Effect, MoveEffect
from src.sim.state import BattleState


@dataclass(frozen=True, kw_only=True)
class Action(ABC):
    actor_id: str

    @abstractmethod
    def is_legal(self, state: BattleState) -> bool: ...

    @abstractmethod
    def resolve(self, state: BattleState) -> list[Effect]: ...


@dataclass(frozen=True, kw_only=True)
class MoveAction(Action):
    target_position: BoardPosition

    def is_legal(self, state: BattleState) -> bool:
        unit = state.get_unit_from_id(self.actor_id)
        if state.get_unit_at_position(self.target_position) is not None:
            return False  # Cannot move to an occupied position
        return (
            distance(unit.position, self.target_position) <= unit.stats.movement_range
        )

    def resolve(self, state: BattleState) -> list[Effect]:
        return [MoveEffect(unit_id=self.actor_id, destination=self.target_position)]
