import pytest

from src.sim.config import BASE_DELAY
from src.sim.modifiers import ModifierOp, Stat, StatModifier, apply_modifiers

ADD, MULTIPLY = ModifierOp.ADD, ModifierOp.MULTIPLY


def mod(op: ModifierOp, value: int, stat: Stat = Stat.MOVEMENT_RANGE) -> StatModifier:
    return StatModifier(stat=stat, op=op, value=value)


@pytest.mark.parametrize(
    ("base", "modifiers", "expected"),
    [
        (3, [], 3),
        (3, [mod(ADD, 2), mod(ADD, -1)], 4),
        # additions come first, whatever the order in the list
        (3, [mod(MULTIPLY, 50), mod(ADD, 2)], 2),
        # a mark and a guard cancel out
        (100, [mod(MULTIPLY, 200), mod(MULTIPLY, 50)], 100),
        # rounding once gives 3; rounding at each step would give 2
        (3, [mod(MULTIPLY, 50), mod(MULTIPLY, 200)], 3),
        (3, [mod(MULTIPLY, 0)], 0),
        (3, [mod(ADD, 50, stat=Stat.SPEED)], 3),
    ],
)
def test_effective_value(
    base: int, modifiers: list[StatModifier], expected: int
) -> None:
    assert apply_modifiers(Stat.MOVEMENT_RANGE, base, modifiers) == expected


@pytest.mark.parametrize(
    ("stat", "base", "modifier", "expected"),
    [
        (Stat.MOVEMENT_RANGE, 2, mod(ADD, -5), 0),
        (Stat.SPEED, 100, mod(MULTIPLY, 0, stat=Stat.SPEED), 1),
        (Stat.SPEED, 100, mod(MULTIPLY, 100_000, stat=Stat.SPEED), BASE_DELAY),
    ],
)
def test_value_is_clamped_to_the_limits(
    stat: Stat, base: int, modifier: StatModifier, expected: int
) -> None:
    assert apply_modifiers(stat, base, [modifier]) == expected


def test_huge_values_stay_exact() -> None:
    # 1000% is ×10; 10**32 is well beyond the integers a float holds exactly
    modifiers = [mod(MULTIPLY, 1000, stat=Stat.INCOMING_DAMAGE)] * 30

    assert apply_modifiers(Stat.INCOMING_DAMAGE, 100, modifiers) == 10**32


def test_modifiers_can_come_from_a_generator() -> None:
    modifiers = (mod(op, value) for op, value in [(ADD, 1), (MULTIPLY, 200)])

    assert apply_modifiers(Stat.MOVEMENT_RANGE, 3, modifiers) == 8


def test_negative_multiplier_is_rejected() -> None:
    with pytest.raises(ValueError):
        mod(MULTIPLY, -1)
