from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import final

from src.sim.board import BoardPosition, reachable_positions
from src.sim.effects import Effect, EndTurnEffect, MoveEffect
from src.sim.state import BattleState


@dataclass(frozen=True, kw_only=True)
class Action(ABC):
    actor_id: str

    @final
    def is_legal(self, state: BattleState) -> bool:
        # Rules shared by every action, then the action-specific ones
        return self.actor_id == state.current_unit_id and self._is_legal(state)

    @abstractmethod
    def _is_legal(self, state: BattleState) -> bool: ...

    @abstractmethod
    def resolve(self, state: BattleState) -> list[Effect]: ...


def legal_destinations(state: BattleState, unit_id: str) -> dict[BoardPosition, int]:
    """Caselle in cui l'unità può muoversi, con il numero di passi per arrivarci."""
    unit = state.get_unit_from_id(unit_id)
    # this will change and be expanded if we include terrain or other types of
    # entities -> we can move it in the state
    blocked_positions = {u.position for u in state.units.values() if u.id != unit_id}
    destinations = reachable_positions(
        state.board, unit.position, unit.stats.movement_range, blocked_positions
    )
    del destinations[unit.position]  # restare fermi non è una mossa
    return destinations


@dataclass(frozen=True, kw_only=True)
class MoveAction(Action):
    target_position: BoardPosition

    def _is_legal(self, state: BattleState) -> bool:
        return not state.has_moved and self.target_position in legal_destinations(
            state, self.actor_id
        )

    def resolve(self, state: BattleState) -> list[Effect]:
        return [MoveEffect(unit_id=self.actor_id, destination=self.target_position)]


@dataclass(frozen=True, kw_only=True)
class EndTurnAction(Action):
    def _is_legal(self, state: BattleState) -> bool:
        return True

    def resolve(self, state: BattleState) -> list[Effect]:
        return [EndTurnEffect(unit_id=self.actor_id)]
