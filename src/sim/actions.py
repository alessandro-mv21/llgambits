from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import final

from src.sim.board import BoardPosition, distance, reachable_positions
from src.sim.effects import (
    DamageEffect,
    Effect,
    EndTurnEffect,
    MoveEffect,
    SpendActionEffect,
    SpendMoveEffect,
)
from src.sim.state import BattleState

FIXED_DAMAGE = 2


class IllegalActionError(ValueError):
    """An action cannot be executed in the current battle state."""


@dataclass(frozen=True, kw_only=True)
class Action(ABC):
    actor_id: str

    @final
    def is_legal(self, state: BattleState) -> bool:
        try:
            self.validate(state)
        except IllegalActionError:
            return False
        return True

    @final
    def validate(self, state: BattleState) -> None:
        """Raise IllegalActionError if the action is illegal; do not mutate state."""
        # Rules shared by every action, then the action-specific ones
        if self.actor_id not in state.units:
            raise IllegalActionError(f"Unknown unit: {self.actor_id}.")
        if self.actor_id != state.turn_state.unit_id:
            raise IllegalActionError(
                f"It is {state.turn_state.unit_id}'s turn, not {self.actor_id}'s."
            )
        self._validate(state)

    @abstractmethod
    def _validate(self, state: BattleState) -> None: ...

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


def legal_targets(state: BattleState, unit_id: str) -> list[str]:
    """Units that can be attacked by the given unit."""
    unit = state.get_unit_from_id(unit_id)
    targets = []
    for other in state.units.values():
        if other.id == unit_id:
            continue
        if other.team == unit.team:
            continue
        if not other.is_alive:
            continue
        if distance(unit.position, other.position) <= unit.stats.attack_range:
            targets.append(other.id)
    return targets


@dataclass(frozen=True, kw_only=True)
class MoveAction(Action):
    target_position: BoardPosition

    def _validate(self, state: BattleState) -> None:
        if state.turn_state.has_moved:
            raise IllegalActionError(f"{self.actor_id} has already moved this turn.")
        if not state.board.in_bounds(self.target_position):
            raise IllegalActionError("Destination is outside the board.")
        unit = state.get_unit_from_id(self.actor_id)
        if self.target_position == unit.position:
            raise IllegalActionError("Destination is the unit's current position.")
        if state.get_unit_at_position(self.target_position) is not None:
            raise IllegalActionError("Destination is occupied by another unit.")
        if self.target_position not in legal_destinations(state, self.actor_id):
            raise IllegalActionError(
                f"Destination cannot be reached within {unit.stats.movement_range} "
                "steps without crossing occupied cells."
            )

    def resolve(self, state: BattleState) -> list[Effect]:
        return [
            MoveEffect(unit_id=self.actor_id, destination=self.target_position),
            SpendMoveEffect(unit_id=self.actor_id),
        ]


@dataclass(frozen=True, kw_only=True)
class AttackAction(Action):
    target_id: str

    def _validate(self, state: BattleState) -> None:
        if state.turn_state.has_acted:
            raise IllegalActionError(
                f"{self.actor_id} has already attacked or used a skill this turn."
            )
        if self.target_id not in state.units:
            raise IllegalActionError(f"Unknown target unit: {self.target_id}.")
        if self.target_id not in legal_targets(state, self.actor_id):
            raise IllegalActionError(
                f"Target {self.target_id} is not a valid target for {self.actor_id}."
            )

    def calculate_damage(self, state: BattleState) -> int:
        return FIXED_DAMAGE

    def resolve(self, state: BattleState) -> list[Effect]:
        return [
            DamageEffect(
                unit_id=self.actor_id,
                target_id=self.target_id,
                damage=self.calculate_damage(state),
            ),
            SpendActionEffect(unit_id=self.actor_id),
        ]


@dataclass(frozen=True, kw_only=True)
class EndTurnAction(Action):
    def _validate(self, state: BattleState) -> None:
        pass

    def resolve(self, state: BattleState) -> list[Effect]:
        return [EndTurnEffect(unit_id=self.actor_id)]
