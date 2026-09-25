from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from typing import assert_never, final

from src.sim.board import BoardPosition, distance, reachable_positions
from src.sim.damage import DamageHit
from src.sim.effects import (
    DamageEffect,
    Effect,
    EndTurnEffect,
    MoveEffect,
    SpendActionEffect,
    SpendMoveEffect,
)
from src.sim.skills import (
    DamageSpec,
    EffectSpec,
    SkillDef,
    TargetSide,
    UnitTargeting,
)
from src.sim.state import BattleState
from src.sim.unit import BattleUnit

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


def _matches_side(side: TargetSide, actor: BattleUnit, other: BattleUnit) -> bool:
    match side:
        case TargetSide.ENEMY:
            return other.team != actor.team
        case TargetSide.ALLY:
            return other.team == actor.team
        case TargetSide.SELF:
            return other.id == actor.id
        case TargetSide.ANY:
            return True
        case _:
            assert_never(side)


def unit_targets(
    state: BattleState, unit_id: str, targeting: UnitTargeting
) -> list[str]:
    """Units the given unit could target with the rule, ignoring turn resources."""
    unit = state.get_unit_from_id(unit_id)
    return [
        other.id
        for other in state.units.values()
        if _matches_side(targeting.side, unit, other)
        and (other.is_alive or not targeting.requires_alive)
        and distance(unit.position, other.position) <= targeting.range
    ]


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


def build_effects(spec: EffectSpec, actor_id: str, target_id: str) -> list[Effect]:
    """Turn one effect of a skill definition into the effects of this use."""
    match spec:
        case DamageSpec(amount=amount):
            hit = DamageHit(source_id=actor_id, target_id=target_id, base=amount)
            return [DamageEffect(hit=hit)]
        case _:
            raise TypeError(f"Unsupported effect spec: {type(spec).__name__}")


def skill_effects(skill: SkillDef, actor_id: str, target_id: str) -> list[Effect]:
    """Effects of one use of the skill: its own effects in order, then the cost."""
    effects: list[Effect] = []
    for spec in skill.effects:
        effects.extend(build_effects(spec, actor_id, target_id))
    effects.append(SpendActionEffect(unit_id=actor_id))
    return effects


# Every unit has it, so it lives here rather than in the battle's catalog.
# Its range is replaced by the attacker's attack_range.
BASIC_ATTACK = SkillDef(
    id="basic_attack",
    name="Attacco",
    targeting=UnitTargeting(side=TargetSide.ENEMY, range=1),
    effects=(DamageSpec(amount=FIXED_DAMAGE),),
)


@dataclass(frozen=True, kw_only=True)
class AttackAction(Action):
    target_id: str

    @staticmethod
    def legal_targets(state: BattleState, unit_id: str) -> list[str]:
        """Units the given unit could attack, ignoring turn resources."""
        attack_range = state.get_unit_from_id(unit_id).stats.attack_range
        targeting = replace(BASIC_ATTACK.targeting, range=attack_range)
        return unit_targets(state, unit_id, targeting)

    def _validate(self, state: BattleState) -> None:
        if state.turn_state.has_acted:
            raise IllegalActionError(
                f"{self.actor_id} has already attacked or used a skill this turn."
            )
        if self.target_id not in state.units:
            raise IllegalActionError(f"Unknown target unit: {self.target_id}.")
        if self.target_id not in self.legal_targets(state, self.actor_id):
            raise IllegalActionError(
                f"Target {self.target_id} is not a valid target for {self.actor_id}."
            )

    def resolve(self, state: BattleState) -> list[Effect]:
        return skill_effects(BASIC_ATTACK, self.actor_id, self.target_id)


@dataclass(frozen=True, kw_only=True)
class UseSkillAction(Action):
    skill_id: str
    target_id: str

    @staticmethod
    def legal_targets(state: BattleState, unit_id: str, skill_id: str) -> list[str]:
        """Units the given unit could target with the skill, ignoring turn resources."""
        return unit_targets(state, unit_id, state.skills[skill_id].targeting)

    def _validate(self, state: BattleState) -> None:
        if state.turn_state.has_acted:
            raise IllegalActionError(
                f"{self.actor_id} has already attacked or used a skill this turn."
            )
        if self.skill_id not in state.get_unit_from_id(self.actor_id).skill_ids:
            raise IllegalActionError(
                f"{self.actor_id} does not have the skill {self.skill_id}."
            )
        if self.target_id not in state.units:
            raise IllegalActionError(f"Unknown target unit: {self.target_id}.")
        if self.target_id not in self.legal_targets(
            state, self.actor_id, self.skill_id
        ):
            raise IllegalActionError(
                f"Target {self.target_id} is not a valid target for {self.skill_id}."
            )

    def resolve(self, state: BattleState) -> list[Effect]:
        skill = state.skills[self.skill_id]
        return skill_effects(skill, self.actor_id, self.target_id)


@dataclass(frozen=True, kw_only=True)
class EndTurnAction(Action):
    def _validate(self, state: BattleState) -> None:
        pass

    def resolve(self, state: BattleState) -> list[Effect]:
        return [EndTurnEffect(unit_id=self.actor_id)]
