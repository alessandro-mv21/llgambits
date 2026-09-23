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
