import pytest

from tests.engine.helpers import ScriptedDice, make_catalog, scenario, unit


def test_make_catalog_rejects_what_is_not_a_kind_of_content():
    with pytest.raises(TypeError, match="skill"):
        make_catalog(skill=[{"id": "s"}])


def test_make_catalog_rejects_scenario_together_with_scenarios():
    with pytest.raises(TypeError, match="scenario"):
        make_catalog(scenario(unit("a")), scenarios=[scenario(unit("b"))])


def test_scripted_dice_give_their_numbers_in_order_and_count_what_is_left():
    dice = ScriptedDice(percents=[7, 8, 9], rolls=[101])
    assert dice.left() == (3, 1)
    assert (dice.percent(), dice.damage_roll(), dice.percent()) == (7, 101, 8)
    assert dice.left() == (1, 0)


def test_scripted_dice_refuse_a_roll_nobody_scripted():
    dice = ScriptedDice(percents=[1])
    dice.percent()
    with pytest.raises(AssertionError):
        dice.percent()
    with pytest.raises(AssertionError):
        dice.damage_roll()
