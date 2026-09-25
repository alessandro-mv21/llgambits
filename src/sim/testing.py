"""Helpers for building battle objects in tests."""

from src.sim.board import BoardPosition
from src.sim.unit import BattleUnit, UnitStats


def create_test_unit(
    position: BoardPosition,
    unit_id: str = "test_unit",
    team: str = "test_team",
    max_hp: int = 10,
    movement_range: int = 3,
    attack: int = 5,
    attack_range: int = 1,
    speed: int = 100,
) -> BattleUnit:
    """Build a unit at full health with no skills.

    Args:
        position: The cell the unit occupies.
        unit_id: ID of the unit.
        team: Team of the unit.
        max_hp: Maximum hit points, also used as current hit points.
        movement_range: Maximum steps per move.
        attack: Attack statistic.
        attack_range: Range of the basic attack.
        speed: Initiative.

    Returns:
        A new unit.
    """
    return BattleUnit(
        id=unit_id,
        team=team,
        position=position,
        stats=UnitStats(
            max_hp=max_hp,
            movement_range=movement_range,
            attack=attack,
            attack_range=attack_range,
            speed=speed,
        ),
        current_hp=max_hp,
    )
