"""Helpers for building battle objects in tests."""

from src.sim.board import BoardPosition
from src.sim.damage import DamageResult, DamageStep, DamageStepName
from src.sim.skills import DamageDef, SkillDef, TargetSide, UnitTargeting
from src.sim.unit import BattleUnit, Team, UnitStats

ATTACK = SkillDef(
    id="attack",
    name="Attack",
    targeting=UnitTargeting(side=TargetSide.ENEMY, max_distance=1),
    effects=(DamageDef(power=2),),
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
    skill_ids: tuple[str, ...] = (),
) -> BattleUnit:
    """Build a unit at full health.

    Args:
        position: The cell the unit occupies.
        unit_id: ID of the unit.
        team: Team of the unit.
        max_hp: Maximum hit points, also used as current hit points.
        movement_range: Maximum steps per move.
        attack: Attack statistic; with 100, a skill's power equals its damage.
        defence: Defence statistic.
        speed: Initiative.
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
        ),
        current_hp=max_hp,
        skill_ids=skill_ids,
    )


def plain_hit_result(base: int, defence: int = 0) -> DamageResult:
    """Build the damage result of a direct hit with no multipliers.

    Args:
        base: Base damage of the hit.
        defence: The target's defence.

    Returns:
        The steps of the hit: defence subtracts from the damage, the
        multiplier leaves it as it is; at least 1 damage.
    """
    after_defence = max(0, base - defence)
    steps = [
        DamageStep(label=DamageStepName.BASE, total=base),
        DamageStep(label=DamageStepName.DEFENCE, total=after_defence),
        DamageStep(label=DamageStepName.MULTIPLIER, total=after_defence),
    ]
    if after_defence < 1:
        steps.append(DamageStep(label=DamageStepName.MINIMUM, total=1))
    return DamageResult(steps=tuple(steps))
