"""Helpers for building battle objects in tests."""

from src.sim.board import BoardPosition
from src.sim.commands import UseSkillCommand
from src.sim.config import DEFAULT_AP_PER_TURN, DEFAULT_MAX_AP
from src.sim.damage import DamageResult, DamageStep, DamageStepName
from src.sim.dice import Dice
from src.sim.skills import (
    DamageDef,
    EffectDef,
    Recipients,
    Relation,
    SkillDef,
    SkillEffect,
    UnitsInArea,
)
from src.sim.state import BattleState
from src.sim.unit import BattleUnit, Team, UnitStats


class FixedDice(Dice):
    """Dice that always draw the same values, for tests that check exact damage.

    Attributes:
        roll: The roll percentage of every direct hit.
        always_critical: Whether every direct hit is critical, whatever the
            chance.
    """

    def __init__(self, roll: int = 100, *, always_critical: bool = False) -> None:
        """Fix the values drawn.

        Args:
            roll: The roll percentage of every direct hit; 100 changes nothing.
            always_critical: Whether every direct hit is critical.
        """
        super().__init__(seed=0)
        self.roll = roll
        self.always_critical = always_critical

    def damage_roll(self) -> int:
        """Return the fixed roll."""
        return self.roll

    def critical(self, chance: int) -> bool:
        """Return the fixed answer, whatever the chance."""
        return self.always_critical


def effects_on(on: Recipients, *effects: EffectDef) -> tuple[SkillEffect, ...]:
    """Send some effects to the same recipients, for a skill's effects.

    Args:
        on: The recipients of every effect.
        effects: What the effects do, in order.

    Returns:
        One SkillEffect per effect, in the same order.
    """
    return tuple(SkillEffect(on=on, effect=effect) for effect in effects)


ATTACK = SkillDef(
    id="attack",
    name="Attack",
    max_distance=1,
    effects=(
        SkillEffect(on=UnitsInArea(side=Relation.ENEMY), effect=DamageDef(power=2)),
    ),
)
"""A melee attack for tests, independent of the skill files.

Test units have ATTACK 100, so a power of 2 deals 2 damage to a unit with no
defence: in tests, power reads as damage.
"""


def create_test_unit(
    position: BoardPosition,
    unit_id: str = "test_unit",
    team: Team = Team.PLAYER,
    max_hp: int = 10,
    movement_range: int = 3,
    attack: int = 100,
    defence: int = 0,
    speed: int = 100,
    max_ap: int = DEFAULT_MAX_AP,
    ap_per_turn: int = DEFAULT_AP_PER_TURN,
    skill_ids: tuple[str, ...] = (),
) -> BattleUnit:
    """Build a unit at full health and action points.

    Args:
        position: The cell the unit occupies.
        unit_id: ID of the unit.
        team: Team of the unit.
        max_hp: Maximum hit points, also used as current hit points.
        movement_range: Maximum steps per move.
        attack: Attack statistic; with 100, a skill's power equals its damage.
        defence: Defence statistic.
        speed: Initiative.
        max_ap: Maximum action points, also used as current action points.
        ap_per_turn: Action points regained at the start of each turn.
        skill_ids: IDs of the unit's skills, which the battle's catalog
            must contain.

    Returns:
        A new unit.
    """
    return BattleUnit(
        id=unit_id,
        team=team,
        position=position,
        base_stats=UnitStats(
            max_hp=max_hp,
            movement_range=movement_range,
            attack=attack,
            defence=defence,
            speed=speed,
            max_ap=max_ap,
            ap_per_turn=ap_per_turn,
        ),
        current_hp=max_hp,
        current_ap=max_ap,
        skill_ids=skill_ids,
    )


def plain_hit_result(base: int, defence: int = 0) -> DamageResult:
    """Build the damage result of a direct physical hit with no multipliers.

    The roll is 100%, as with FixedDice, and the hit is not critical.

    Args:
        base: Base damage of the hit.
        defence: The target's defence.

    Returns:
        The steps of the hit: defence subtracts from the damage, the roll
        and the multiplier leave it as it is; at least 1 damage.
    """
    after_defence = max(0, base - defence)
    steps = [
        DamageStep(label=DamageStepName.BASE, total=base),
        DamageStep(label=DamageStepName.DEFENCE, total=after_defence),
        DamageStep(label=DamageStepName.ROLL, total=after_defence),
        DamageStep(label=DamageStepName.MULTIPLIER, total=after_defence),
    ]
    if after_defence < 1:
        steps.append(DamageStep(label=DamageStepName.MINIMUM, total=1))
    return DamageResult(steps=tuple(steps))


def use_skill(
    state: BattleState, actor_id: str, skill_id: str, target_id: str
) -> UseSkillCommand:
    """Build the command that aims a skill at the cell of a unit.

    Args:
        state: The battle state, to find the unit's cell.
        actor_id: ID of the unit using the skill.
        skill_id: ID of the skill.
        target_id: ID of the unit whose cell is aimed at.

    Returns:
        The command; its legality is not checked.
    """
    return UseSkillCommand(
        actor_id=actor_id,
        skill_id=skill_id,
        aim=state.unit(target_id).position,
    )


def units_at(state: BattleState, cells: list[BoardPosition]) -> list[str]:
    """Name the units on some cells, such as the valid aims of a skill.

    Args:
        state: The battle state.
        cells: The cells, in order.

    Returns:
        The IDs of the units on the cells, in the same order; cells without
        units are left out.
    """
    return [unit.id for cell in cells if (unit := state.unit_at(cell)) is not None]
