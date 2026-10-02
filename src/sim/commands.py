"""Actions: the commands a unit can issue on its turn.

A command is validated against the state, then resolved into the effects that
carry it out. Neither step modifies the state.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import final

from src.sim.board import BoardPosition
from src.sim.damage import DamageKind
from src.sim.effects import (
    Effect,
    EndTurnEffect,
    MoveEffect,
    SpendActionEffect,
    SpendAPEffect,
    SpendMoveEffect,
    effects_from_def,
)
from src.sim.modifiers import Stat
from src.sim.skills import SkillDef
from src.sim.state import BattleState
from src.sim.targeting import (
    candidate_aims,
    reachable_destinations,
    recipients,
    valid_aims,
)


class IllegalCommandError(ValueError):
    """A command cannot be executed in the current battle state."""


@dataclass(frozen=True, kw_only=True)
class Command(ABC):
    """Base class of every command.

    Attributes:
        actor_id: ID of the unit issuing the command.
    """

    actor_id: str

    @final
    def is_legal(self, state: BattleState) -> bool:
        """Tell whether the command could be executed now.

        Args:
            state: The battle state; not modified.

        Returns:
            True if validate would not raise.
        """
        try:
            self.validate(state)
        except IllegalCommandError:
            return False
        return True

    @final
    def validate(self, state: BattleState) -> None:
        """Check that the command can be executed now, without modifying the state.

        The battle must not be over, and the actor must exist and be the unit
        whose turn it is; then the rules of the specific command apply.

        Args:
            state: The battle state.

        Raises:
            IllegalCommandError: If any rule is violated; the message says which.
        """
        if state.is_over:
            raise IllegalCommandError("The battle is over.")
        if self.actor_id not in state.units:
            raise IllegalCommandError(f"Unknown unit: {self.actor_id}.")
        if self.actor_id != state.turn_state.unit_id:
            raise IllegalCommandError(
                f"It is {state.turn_state.unit_id}'s turn, not {self.actor_id}'s."
            )
        self._validate(state)

    @abstractmethod
    def _validate(self, state: BattleState) -> None:
        """Check the rules specific to this command.

        Called by validate after the shared rules have passed.

        Args:
            state: The battle state; not modified.

        Raises:
            IllegalCommandError: If a rule of this command is violated.
        """

    @abstractmethod
    def resolve(self, state: BattleState) -> list[Effect]:
        """Build the effects that carry out the command.

        Only meaningful after validate has passed on the same state.

        Args:
            state: The battle state; not modified.

        Returns:
            The effects to apply, in order.
        """


@dataclass(frozen=True, kw_only=True)
class MoveCommand(Command):
    """Move the actor to a reachable cell, spending the turn's move.

    Attributes:
        target_position: The destination cell.
    """

    target_position: BoardPosition

    def _validate(self, state: BattleState) -> None:
        """Check the move is still available and the destination is reachable.

        Destinations outside the board, on the actor's cell, on an obstacle or
        on an occupied cell each get their own message; any other destination
        must be among targeting.reachable_destinations.

        Raises:
            IllegalCommandError: If the actor has already moved this turn or
                the destination cannot be reached.
        """
        if state.turn_state.has_moved:
            raise IllegalCommandError(f"{self.actor_id} has already moved this turn.")
        if not state.board.in_bounds(self.target_position):
            raise IllegalCommandError("Destination is outside the board.")
        unit = state.unit(self.actor_id)
        if self.target_position == unit.position:
            raise IllegalCommandError("Destination is the unit's current position.")
        if state.board.is_blocked(self.target_position):
            raise IllegalCommandError("Destination is an obstacle.")
        if state.unit_at(self.target_position) is not None:
            raise IllegalCommandError("Destination is occupied by another unit.")
        if self.target_position not in reachable_destinations(state, self.actor_id):
            raise IllegalCommandError(
                f"Destination cannot be reached within {unit.stat(Stat.MOVEMENT_RANGE)} "
                "steps without crossing obstacles or occupied cells."
            )

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return a MoveEffect followed by a SpendMoveEffect."""
        return [
            MoveEffect(unit_id=self.actor_id, destination=self.target_position),
            SpendMoveEffect(unit_id=self.actor_id),
        ]


def skill_use_effects(
    skill: SkillDef, actor_id: str, recipient_ids: list[str]
) -> list[Effect]:
    """Build every effect of one use of a skill.

    Each effect of the skill is applied to every recipient before the next
    effect starts.

    Args:
        skill: The skill being used.
        actor_id: ID of the unit using it.
        recipient_ids: IDs of the units the skill affects, in order.

    Returns:
        For each definition in the skill's order, its effects on each
        recipient in order; then a SpendAPEffect if the skill costs any
        action points, and a SpendActionEffect.
    """
    effects: list[Effect] = []
    for effect_def in skill.effects:
        for recipient_id in recipient_ids:
            effects.extend(
                effects_from_def(
                    effect_def, actor_id, recipient_id, damage_kind=DamageKind.DIRECT
                )
            )
    if skill.cost_ap > 0:
        effects.append(SpendAPEffect(unit_id=actor_id, amount=skill.cost_ap))
    effects.append(SpendActionEffect(unit_id=actor_id))
    return effects


@dataclass(frozen=True, kw_only=True)
class UseSkillCommand(Command):
    """Use one of the actor's skills aimed at a cell, spending the turn's action.

    Attributes:
        skill_id: ID of a skill in the battle's catalog; the actor must have it
            in its skill_ids.
        target_position: The aimed cell; the skill's targeting rule decides
            whom it affects there.
    """

    skill_id: str
    target_position: BoardPosition

    @staticmethod
    def targets_in_range(
        state: BattleState, unit_id: str, skill_id: str
    ) -> list[BoardPosition]:
        """List the cells a unit could aim a skill at, ignoring turn resources.

        Args:
            state: The battle state.
            unit_id: ID of the unit using the skill.
            skill_id: ID of a skill in the battle's catalog.

        Returns:
            The valid aims of the skill's targeting rule; see
            targeting.valid_aims.

        Raises:
            KeyError: If the skill is not in the catalog.
        """
        return valid_aims(state, unit_id, state.skills[skill_id].targeting)

    def skill(self, state: BattleState) -> SkillDef:
        """Return the skill from the battle's catalog.

        Args:
            state: The battle state.

        Returns:
            The skill definition to validate and resolve.

        Raises:
            IllegalCommandError: If the actor does not have the skill.
        """
        if self.skill_id not in state.unit(self.actor_id).skill_ids:
            raise IllegalCommandError(
                f"{self.actor_id} does not have the skill {self.skill_id}."
            )
        return state.skills[self.skill_id]

    def _validate(self, state: BattleState) -> None:
        """Check the command is available, the skill usable and the cell a valid aim.

        Raises:
            IllegalCommandError: If the actor has already acted this turn,
                does not have the skill or enough action points for it, or
                the cell is outside the board, out of the skill's range or
                holds no unit the skill affects.
        """
        if state.turn_state.has_acted:
            raise IllegalCommandError(
                f"{self.actor_id} has already used a skill this turn."
            )
        skill = self.skill(state)
        current_ap = state.unit(self.actor_id).current_ap
        if skill.cost_ap > current_ap:
            raise IllegalCommandError(
                f"{self.actor_id} has {current_ap} AP, "
                f"but {skill.id} costs {skill.cost_ap} AP."
            )
        cell = self.target_position
        if not state.board.in_bounds(cell):
            raise IllegalCommandError("Target cell is outside the board.")
        if cell not in candidate_aims(state, self.actor_id, skill.targeting):
            raise IllegalCommandError(
                f"({cell.x}, {cell.y}) is out of range for {skill.id}."
            )
        if not recipients(state, self.actor_id, skill.targeting, cell):
            raise IllegalCommandError(
                f"{skill.id} would affect no unit at ({cell.x}, {cell.y})."
            )

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return the skill's effects on its recipients, then its costs."""
        recipient_ids = recipients(
            state, self.actor_id, self.skill(state).targeting, self.target_position
        )
        return skill_use_effects(self.skill(state), self.actor_id, recipient_ids)


@dataclass(frozen=True, kw_only=True)
class EndTurnCommand(Command):
    """End the actor's turn; always legal for the unit whose turn it is."""

    def _validate(self, state: BattleState) -> None:
        """Add no rules beyond the shared ones."""

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return a single EndTurnEffect."""
        return [EndTurnEffect(unit_id=self.actor_id)]
