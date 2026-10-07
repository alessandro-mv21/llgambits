import pytest

from src.sim.config import BASE_DELAY
from src.sim.unit import UnitStats


@pytest.mark.parametrize("speed", [0, -1, BASE_DELAY + 1])
def test_speed_out_of_range_is_rejected(speed: int) -> None:
    with pytest.raises(ValueError):
        UnitStats(max_hp=10, movement_range=2, attack=5, defence=0, speed=speed)


@pytest.mark.parametrize("resistance", [-101, 101])
def test_resistance_out_of_range_is_rejected(resistance: int) -> None:
    with pytest.raises(ValueError):
        UnitStats(
            max_hp=10,
            movement_range=2,
            attack=5,
            defence=0,
            speed=100,
            fire_resistance=resistance,
        )


@pytest.mark.parametrize("chance", [-1, 101])
def test_crit_chance_out_of_range_is_rejected(chance: int) -> None:
    with pytest.raises(ValueError):
        UnitStats(
            max_hp=10,
            movement_range=2,
            attack=5,
            defence=0,
            speed=100,
            crit_chance=chance,
        )
