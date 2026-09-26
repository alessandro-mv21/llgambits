"""Helpers for building battle objects in tests."""

from src.sim.board import BoardPosition
from src.sim.skills import DamageDef, SkillDef, TargetSide, UnitTargeting
from src.sim.unit import BattleUnit, Team, UnitStats

ATTACK = SkillDef(
    id="attack",
    name="Attack",
    targeting=UnitTargeting(side=TargetSide.ENEMY, max_distance=1),
    effects=(DamageDef(amount=2),),
)
"""A melee attack for tests, independent of the skill files."""


def create_test_unit(
    position: BoardPosition,
    unit_id: str = "test_unit",
    team: Team = Team.PLAYER,
    max_hp: int = 10,
    movement_range: int = 3,
    attack: int = 5,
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
        attack: Attack statistic.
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
            speed=speed,
        ),
        current_hp=max_hp,
        skill_ids=skill_ids,
    )
