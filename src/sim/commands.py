"""Actions: the commands a unit can issue on its turn.

A command is validated against the state, then resolved into the effects that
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
    HealEffect,
    MoveEffect,
    SpendActionEffect,
    SpendMoveEffect,
)
from src.sim.skills import DamageDef, EffectDef, HealDef, SkillDef, basic_attack_for
from src.sim.state import BattleState
from src.sim.targeting import reachable_destinations, unit_targets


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

        The actor must exist and be the unit whose turn it is; then the rules
        of the specific command apply.

        Args:
            state: The battle state.

        Raises:
            IllegalCommandError: If any rule is violated; the message says which.
        """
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

        Destinations outside the board, on the actor's cell or on an occupied
        cell each get their own message; any other destination must be among
        targeting.reachable_destinations.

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
        if state.unit_at(self.target_position) is not None:
            raise IllegalCommandError("Destination is occupied by another unit.")
        if self.target_position not in reachable_destinations(state, self.actor_id):
            raise IllegalCommandError(
                f"Destination cannot be reached within {unit.stats.movement_range} "
                "steps without crossing occupied cells."
            )

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return a MoveEffect followed by a SpendMoveEffect."""
        return [
            MoveEffect(unit_id=self.actor_id, destination=self.target_position),
            SpendMoveEffect(unit_id=self.actor_id),
        ]


def effects_from_def(
    effect_def: EffectDef, actor_id: str, target_id: str
) -> list[Effect]:
    """Turn one effect description of a skill into effects for a specific use.

    Args:
        effect_def: The effect description from the skill definition.
        actor_id: ID of the unit using the skill.
        target_id: ID of the chosen target.

    Returns:
        The effects that apply the description to these units.

    Raises:
        TypeError: If the type of effect_def is not supported.
    """
    match effect_def:
        case DamageDef(amount=amount):
            hit = DamageHit(source_id=actor_id, target_id=target_id, base=amount)
            return [DamageEffect(hit=hit)]
        case HealDef(max_hp_percent=percent):
            heal = HealEffect(
                source_id=actor_id, target_id=target_id, max_hp_percent=percent
            )
            return [heal]
        case _:
            raise TypeError(
                f"Unsupported effect definition: {type(effect_def).__name__}"
            )


def skill_use_effects(skill: SkillDef, actor_id: str, target_id: str) -> list[Effect]:
    """Build every effect of one use of a skill.

    Args:
        skill: The skill being used.
        actor_id: ID of the unit using it.
        target_id: ID of the chosen target.

    Returns:
        The effects of each definition in the skill's order, followed by a
        SpendActionEffect.
    """
    effects: list[Effect] = []
    for effect_def in skill.effects:
        effects.extend(effects_from_def(effect_def, actor_id, target_id))
    effects.append(SpendActionEffect(unit_id=actor_id))
    return effects


@dataclass(frozen=True, kw_only=True)
class SkillCommand(Command):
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
            IllegalCommandError: If the actor cannot use the skill.
        """

    def _validate(self, state: BattleState) -> None:
        """Check the command is available, the skill usable and the target valid.

        Raises:
            IllegalCommandError: If the actor has already acted this turn,
                cannot use the skill, or the target is unknown or not allowed
                by the skill's targeting.
        """
        if state.turn_state.has_acted:
            raise IllegalCommandError(
                f"{self.actor_id} has already attacked or used a skill this turn."
            )
        skill = self.skill(state)
        if self.target_id not in state.units:
            raise IllegalCommandError(f"Unknown target unit: {self.target_id}.")
        if self.target_id not in unit_targets(state, self.actor_id, skill.targeting):
            raise IllegalCommandError(
                f"Target {self.target_id} is not a valid target for {skill.id}."
            )

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return the skill's effects followed by a SpendActionEffect."""
        return skill_use_effects(self.skill(state), self.actor_id, self.target_id)


@dataclass(frozen=True, kw_only=True)
class AttackCommand(SkillCommand):
    """Use the basic attack, whose range is the actor's attack_range."""

    @staticmethod
    def targets_in_range(state: BattleState, unit_id: str) -> list[str]:
        """List the units a unit could attack, ignoring turn resources.

        Args:
            state: The battle state.
            unit_id: ID of the attacking unit.

        Returns:
            IDs of the living enemies within the unit's attack_range.
        """
        attack = basic_attack_for(state.unit(unit_id))
        return unit_targets(state, unit_id, attack.targeting)

    def skill(self, state: BattleState) -> SkillDef:
        """Return the basic attack with the actor's attack_range."""
        return basic_attack_for(state.unit(self.actor_id))


@dataclass(frozen=True, kw_only=True)
class UseSkillCommand(SkillCommand):
    """Use one of the actor's skills from the battle's catalog.

    Attributes:
        skill_id: ID of the skill; the actor must have it in its skill_ids.
    """

    skill_id: str

    @staticmethod
    def targets_in_range(state: BattleState, unit_id: str, skill_id: str) -> list[str]:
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
            IllegalCommandError: If the actor does not have the skill.
        """
        if self.skill_id not in state.unit(self.actor_id).skill_ids:
            raise IllegalCommandError(
                f"{self.actor_id} does not have the skill {self.skill_id}."
            )
        return state.skills[self.skill_id]


@dataclass(frozen=True, kw_only=True)
class EndTurnCommand(Command):
    """End the actor's turn; always legal for the unit whose turn it is."""

    def _validate(self, state: BattleState) -> None:
        """Add no rules beyond the shared ones."""

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return a single EndTurnEffect."""
        return [EndTurnEffect(unit_id=self.actor_id)]
