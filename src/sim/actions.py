"""Actions: the commands a unit can issue on its turn.

An action is validated against the state, then resolved into the effects that
carry it out. Neither step modifies the state.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import final

from src.sim.board import BoardPosition
from src.sim.damage import DamageHit
from src.sim.effects import (
    DamageEffect,
    Effect,
    EndTurnEffect,
    MoveEffect,
    SpendActionEffect,
    SpendMoveEffect,
)
from src.sim.skills import DamageSpec, EffectSpec, SkillDef, basic_attack_for
from src.sim.state import BattleState
from src.sim.targeting import legal_destinations, unit_targets


class IllegalActionError(ValueError):
    """An action cannot be executed in the current battle state."""


@dataclass(frozen=True, kw_only=True)
class Action(ABC):
    """Base class of every action.

    Attributes:
        actor_id: ID of the unit issuing the action.
    """

    actor_id: str

    @final
    def is_legal(self, state: BattleState) -> bool:
        """Tell whether the action could be executed now.

        Args:
            state: The battle state; not modified.

        Returns:
            True if validate would not raise.
        """
        try:
            self.validate(state)
        except IllegalActionError:
            return False
        return True

    @final
    def validate(self, state: BattleState) -> None:
        """Check that the action can be executed now, without modifying the state.

        The actor must exist and be the unit whose turn it is; then the rules
        of the specific action apply.

        Args:
            state: The battle state.

        Raises:
            IllegalActionError: If any rule is violated; the message says which.
        """
        if self.actor_id not in state.units:
            raise IllegalActionError(f"Unknown unit: {self.actor_id}.")
        if self.actor_id != state.turn_state.unit_id:
            raise IllegalActionError(
                f"It is {state.turn_state.unit_id}'s turn, not {self.actor_id}'s."
            )
        self._validate(state)

    @abstractmethod
    def _validate(self, state: BattleState) -> None:
        """Check the rules specific to this action.

        Called by validate after the shared rules have passed.

        Args:
            state: The battle state; not modified.

        Raises:
            IllegalActionError: If a rule of this action is violated.
        """

    @abstractmethod
    def resolve(self, state: BattleState) -> list[Effect]:
        """Build the effects that carry out the action.

        Only meaningful after validate has passed on the same state.

        Args:
            state: The battle state; not modified.

        Returns:
            The effects to apply, in order.
        """


@dataclass(frozen=True, kw_only=True)
class MoveAction(Action):
    """Move the actor to a reachable cell, spending the turn's move.

    Attributes:
        target_position: The destination cell.
    """

    target_position: BoardPosition

    def _validate(self, state: BattleState) -> None:
        """Check the move is still available and the destination is reachable.

        Destinations outside the board, on the actor's cell or on an occupied
        cell each get their own message; any other destination must be among
        targeting.legal_destinations.

        Raises:
            IllegalActionError: If the actor has already moved this turn or
                the destination cannot be reached.
        """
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
        """Return a MoveEffect followed by a SpendMoveEffect."""
        return [
            MoveEffect(unit_id=self.actor_id, destination=self.target_position),
            SpendMoveEffect(unit_id=self.actor_id),
        ]


def build_effects(spec: EffectSpec, actor_id: str, target_id: str) -> list[Effect]:
    """Turn one effect description of a skill into effects for a specific use.

    Args:
        spec: The effect description from the skill definition.
        actor_id: ID of the unit using the skill.
        target_id: ID of the chosen target.

    Returns:
        The effects that apply the description to these units.

    Raises:
        TypeError: If the spec type is not supported.
    """
    match spec:
        case DamageSpec(amount=amount):
            hit = DamageHit(source_id=actor_id, target_id=target_id, base=amount)
            return [DamageEffect(hit=hit)]
        case _:
            raise TypeError(f"Unsupported effect spec: {type(spec).__name__}")


def skill_effects(skill: SkillDef, actor_id: str, target_id: str) -> list[Effect]:
    """Build every effect of one use of a skill.

    Args:
        skill: The skill being used.
        actor_id: ID of the unit using it.
        target_id: ID of the chosen target.

    Returns:
        The effects of each spec in the skill's order, followed by a
        SpendActionEffect.
    """
    effects: list[Effect] = []
    for spec in skill.effects:
        effects.extend(build_effects(spec, actor_id, target_id))
    effects.append(SpendActionEffect(unit_id=actor_id))
    return effects


@dataclass(frozen=True, kw_only=True)
class SkillAction(Action):
    """Base class for using a skill on a single unit, spending the turn's action.

    Subclasses provide the skill through skill(); validation and resolution
    are shared.

    Attributes:
        target_id: ID of the chosen target.
    """

    target_id: str

    @abstractmethod
    def skill(self, state: BattleState) -> SkillDef:
        """Return the skill as the actor uses it.

        Args:
            state: The battle state.

        Returns:
            The skill definition to validate and resolve.

        Raises:
            IllegalActionError: If the actor cannot use the skill.
        """

    def _validate(self, state: BattleState) -> None:
        """Check the action is available, the skill usable and the target valid.

        Raises:
            IllegalActionError: If the actor has already acted this turn,
                cannot use the skill, or the target is unknown or not allowed
                by the skill's targeting.
        """
        if state.turn_state.has_acted:
            raise IllegalActionError(
                f"{self.actor_id} has already attacked or used a skill this turn."
            )
        skill = self.skill(state)
        if self.target_id not in state.units:
            raise IllegalActionError(f"Unknown target unit: {self.target_id}.")
        if self.target_id not in unit_targets(state, self.actor_id, skill.targeting):
            raise IllegalActionError(
                f"Target {self.target_id} is not a valid target for {skill.id}."
            )

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return the skill's effects followed by a SpendActionEffect."""
        return skill_effects(self.skill(state), self.actor_id, self.target_id)


@dataclass(frozen=True, kw_only=True)
class AttackAction(SkillAction):
    """Use the basic attack, whose range is the actor's attack_range."""

    @staticmethod
    def legal_targets(state: BattleState, unit_id: str) -> list[str]:
        """List the units a unit could attack, ignoring turn resources.

        Args:
            state: The battle state.
            unit_id: ID of the attacking unit.

        Returns:
            IDs of the living enemies within the unit's attack_range.
        """
        attack = basic_attack_for(state.get_unit_from_id(unit_id))
        return unit_targets(state, unit_id, attack.targeting)

    def skill(self, state: BattleState) -> SkillDef:
        """Return the basic attack with the actor's attack_range."""
        return basic_attack_for(state.get_unit_from_id(self.actor_id))


@dataclass(frozen=True, kw_only=True)
class UseSkillAction(SkillAction):
    """Use one of the actor's skills from the battle's catalog.

    Attributes:
        skill_id: ID of the skill; the actor must have it in its skill_ids.
    """

    skill_id: str

    @staticmethod
    def legal_targets(state: BattleState, unit_id: str, skill_id: str) -> list[str]:
        """List the units a unit could target with a skill, ignoring turn resources.

        Args:
            state: The battle state.
            unit_id: ID of the unit using the skill.
            skill_id: ID of a skill in the battle's catalog.

        Returns:
            IDs of the units allowed by the skill's targeting.

        Raises:
            KeyError: If the skill is not in the catalog.
        """
        return unit_targets(state, unit_id, state.skills[skill_id].targeting)

    def skill(self, state: BattleState) -> SkillDef:
        """Return the skill from the battle's catalog.

        Raises:
            IllegalActionError: If the actor does not have the skill.
        """
        if self.skill_id not in state.get_unit_from_id(self.actor_id).skill_ids:
            raise IllegalActionError(
                f"{self.actor_id} does not have the skill {self.skill_id}."
            )
        return state.skills[self.skill_id]


@dataclass(frozen=True, kw_only=True)
class EndTurnAction(Action):
    """End the actor's turn; always legal for the unit whose turn it is."""

    def _validate(self, state: BattleState) -> None:
        """Add no rules beyond the shared ones."""

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return a single EndTurnEffect."""
        return [EndTurnEffect(unit_id=self.actor_id)]
