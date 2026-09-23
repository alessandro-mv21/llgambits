import pytest

from src.sim.config import BASE_DELAY
from src.sim.unit import UnitStats


@pytest.mark.parametrize("speed", [0, -1, BASE_DELAY + 1])
def test_speed_out_of_range_is_rejected(speed: int) -> None:
    with pytest.raises(ValueError):
        UnitStats(max_hp=10, movement_range=2, attack=5, attack_range=1, speed=speed)


@pytest.mark.parametrize("attack_range", [0, -1])
def test_attack_range_below_one_is_rejected(attack_range: int) -> None:
    with pytest.raises(ValueError):
        UnitStats(
            max_hp=10, movement_range=2, attack=5, attack_range=attack_range, speed=100
        )
