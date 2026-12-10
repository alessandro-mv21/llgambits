import copy

import pytest

from src.engine.dice import BattleDice, NeutralDice, Pcg32


def test_pcg32_matches_the_reference_outputs():
    rng = Pcg32(42, stream=54)
    assert [rng.next_u32() for _ in range(3)] == [0xA15C02B7, 0x7B47F409, 0xBA1D3330]


def test_bounded_draws_match_the_spec_vector():
    rng = Pcg32(42, stream=54)
    assert [rng.below(100) for _ in range(3)] == [83, 97, 24]


def test_below_needs_a_non_empty_range():
    with pytest.raises(ValueError):
        Pcg32(1).below(0)


def test_battle_dice_are_reproducible_and_in_range():
    a, b = BattleDice(7), BattleDice(7)
    percents = [a.percent() for _ in range(200)]
    assert percents == [b.percent() for _ in range(200)]
    assert all(0 <= p <= 99 for p in percents)
    assert {a.damage_roll() for _ in range(200)} == set(range(95, 106))


def test_a_copy_of_the_dice_continues_on_its_own():
    dice = BattleDice(3)
    dice.percent()
    twin = copy.deepcopy(dice)
    assert [dice.percent() for _ in range(5)] == [twin.percent() for _ in range(5)]


def test_neutral_dice_allow_only_certain_outcomes():
    dice = NeutralDice()
    assert (dice.percent(), dice.damage_roll()) == (99, 100)
