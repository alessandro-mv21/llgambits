from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.effects import Effect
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
