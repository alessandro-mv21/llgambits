"""The computation of indirect damage, step by step."""

import pytest

from src.engine.damage import DamageResult, indirect_damage
from src.engine.defs.effects import DamageEffect
from src.engine.state import StatusInstance
from tests.engine.helpers import make_catalog, make_state, scenario, unit

FOCUS = {
    "id": "focus",
    "name": "Focus",
    "modifiers": [
        {
            "stat": "attack",
            "op": "mul",
            "value": 200,
            "if": {"has_status": "wet", "of": "other"},
        }
    ],
}
THICK = {
    "id": "thick",
    "name": "Thick",
    "modifiers": [
        {
            "stat": "incoming_damage",
            "op": "mul",
            "value": 50,
            "if": {"has_status": "wet", "of": "other"},
        },
        {"stat": "resistance.fire", "op": "add", "value": 50},
        {
            "stat": "resistance.fire",
            "op": "add",
            "value": 25,
            "if": {"has_status": "wet", "of": "other"},
        },
    ],
}
WET = {"id": "wet", "name": "Wet"}


def world(a_stats=None, b_stats=None, **b_fields):
    """a (attack 20) and b (60 maximum hit points) on a board."""
    return make_state(
        make_catalog(
            elements=[{"id": "fire", "name": "Fire"}],
            statuses=[WET],
            passives=[FOCUS, THICK],
            scenario=scenario(
                unit("a", stats={"attack": 20} | (a_stats or {})),
                unit(
                    "b",
                    team="opponent",
                    at=(1, 0),
                    stats={"max_hp": 60} | (b_stats or {}),
                    **b_fields,
                ),
            ),
        )
    )


def damage(state, source="a", **fields):
    return indirect_damage(state, DamageEffect(type="damage", **fields), "b", source)


def test_a_result_is_the_amount_the_steps_that_led_to_it_and_whether_it_was_immune():
    result = damage(world(), power=50, element="fire")
    assert result == DamageResult(
        10, (("base", 10), ("element", 10), ("multiplier", 10)), False, "fire"
    )


@pytest.mark.parametrize(
    ("attack", "power", "base"),
    [(20, 33, 6), (20, 100, 20), (20, 150, 30), (20, 5, 1), (20, 4, 0), (7, 100, 7)],
)
def test_the_base_is_the_attack_of_the_source_times_the_power_rounded_down(
    attack, power, base
):
    result = damage(world({"attack": attack}), power=power)
    assert result.steps[0] == ("base", base)


@pytest.mark.parametrize(
    ("max_hp", "percent", "base"),
    [(60, 10, 6), (60, 7, 4), (60, 100, 60), (60, 150, 90), (1, 99, 0)],
)
def test_the_base_can_be_a_percentage_of_the_maximum_hit_points_rounded_down(
    max_hp, percent, base
):
    result = damage(world(b_stats={"max_hp": max_hp}), max_hp_percent=percent)
    assert result.steps[0] == ("base", base)


def test_the_percentage_reads_the_effective_maximum_and_needs_no_source():
    state = make_state(
        make_catalog(
            statuses=[
                {
                    "id": "sturdy",
                    "name": "Sturdy",
                    "modifiers": [{"stat": "max_hp", "op": "add", "value": 40}],
                }
            ],
            scenario=scenario(unit("a"), unit("b", team="opponent", at=(1, 0))),
        )
    )
    assert damage(state, source=None, max_hp_percent=10).amount == 10
    state.units["b"].statuses.append(StatusInstance("sturdy", None, 1, None, 1, 0))
    assert damage(state, source=None, max_hp_percent=10).amount == 14


def test_the_power_reads_the_effective_attack():
    state = world()
    state.units["a"].statuses.append(StatusInstance("wet", None, None, None, 1, 0))
    assert damage(state, power=50).amount == 10


def test_neither_defence_nor_outgoing_damage_count():
    state = world({"outgoing_damage": 300}, {"defence": 50})
    assert damage(state, power=50).steps == (("base", 10), ("multiplier", 10))


def test_a_physical_damage_has_no_element_step_even_with_resistances():
    state = world(b_stats={"resistances": {"fire": 100}})
    result = damage(state, power=50)
    assert [name for name, _ in result.steps] == ["base", "multiplier"]
    assert (result.amount, result.immune, result.element) == (10, False, "physical")


@pytest.mark.parametrize(
    ("resistance", "element"),
    [(0, 10), (50, 5), (-50, 15), (-100, 20), (99, 0), (100, 0)],
)
def test_an_element_is_scaled_by_the_resistance_to_it(resistance, element):
    state = world(b_stats={"resistances": {"fire": resistance}})
    result = damage(state, power=50, element="fire")
    assert result.steps[1] == ("element", element)


@pytest.mark.parametrize(
    ("base", "resistance", "element"),
    [(5, 33, 3), (5, -33, 6), (1, 50, 0), (1, -50, 1), (7, 1, 6)],
)
def test_the_element_rounds_down_with_resistances_either_way(base, resistance, element):
    """5 x 67 / 100 is 3.35 and 5 x 133 / 100 is 6.65: both round down.

    Every operand is at least 0 (the base, and 100 minus a resistance that is
    between -100 and 100), so rounding down and truncating are the same.
    """
    state = world({"attack": base}, {"resistances": {"fire": resistance}})
    assert damage(state, power=100, element="fire").steps[1] == ("element", element)


def test_the_resistance_counts_the_modifiers_of_the_target():
    state = world()
    state.units["b"].passives = ("thick",)
    assert damage(state, power=100, element="fire").steps[1] == ("element", 10)
    # 25 more while the source is wet (read with the source as the other unit).
    state.units["a"].statuses.append(StatusInstance("wet", None, None, None, 1, 0))
    assert damage(state, power=100, element="fire").steps[1] == ("element", 5)


@pytest.mark.parametrize(
    ("incoming", "multiplier"),
    [(100, 7), (150, 10), (50, 3), (1, 0), (0, 0), (300, 21)],
)
def test_the_multiplier_is_the_incoming_damage_of_the_target_rounded_down(
    incoming, multiplier
):
    state = world({"attack": 7}, {"incoming_damage": incoming})
    result = damage(state, power=100)
    assert dict(result.steps)["multiplier"] == multiplier
    assert result.immune is (incoming == 0)


def test_each_step_works_on_the_one_before():
    state = world({"attack": 99}, {"incoming_damage": 150, "resistances": {"fire": 33}})
    # 99 x 67 / 100 = 66.33 -> 66, then 66 x 150 / 100 = 99.
    assert damage(state, power=100, element="fire").steps == (
        ("base", 99),
        ("element", 66),
        ("multiplier", 99),
    )


def test_the_stats_of_the_source_are_read_against_the_target_and_the_other_way():
    state = world()
    state.units["a"].passives = ("focus",)
    state.units["b"].passives = ("thick",)
    wet = StatusInstance("wet", None, None, None, 1, 0)
    # Neither condition holds: nobody is wet.
    assert damage(state, power=100).amount == 20
    state.units["b"].statuses.append(wet)
    # b is wet: the attack of a doubles (read with b as the other unit).
    assert damage(state, power=100).amount == 40
    state.units["b"].statuses.clear()
    state.units["a"].statuses.append(wet)
    # a is wet: b takes half (read with a as the other unit).
    assert damage(state, power=100).amount == 10


def test_the_minimum_is_one_when_nothing_is_left_and_nothing_is_immune():
    result = damage(world(), power=4)
    assert result == DamageResult(
        1, (("base", 0), ("multiplier", 0), ("minimum", 1)), False, "physical"
    )


@pytest.mark.parametrize(
    ("stats", "steps"),
    [
        (
            {"resistances": {"fire": 50}},
            [("base", 1), ("element", 0), ("multiplier", 0)],
        ),
        ({"incoming_damage": 50}, [("base", 1), ("element", 1), ("multiplier", 0)]),
    ],
)
def test_the_minimum_applies_when_a_step_rounds_everything_away(stats, steps):
    state = world({"attack": 1}, stats)
    result = damage(state, power=100, element="fire")
    assert result.steps == (*steps, ("minimum", 1))
    assert (result.amount, result.immune) == (1, False)


@pytest.mark.parametrize("power", [5, 6, 100])
def test_no_minimum_step_when_the_damage_is_already_at_least_one(power):
    result = damage(world(), power=power)
    assert [name for name, _ in result.steps] == ["base", "multiplier"]
    assert result.amount == 20 * power // 100


@pytest.mark.parametrize(
    "b_stats",
    [{"resistances": {"fire": 100}}, {"incoming_damage": 0}],
    ids=["resistance 100", "incoming damage 0"],
)
@pytest.mark.parametrize("power", [0, 100])
def test_an_immune_target_takes_nothing_and_gets_no_minimum(b_stats, power):
    result = damage(world(b_stats=b_stats), power=power, element="fire")
    assert (result.amount, result.immune) == (0, True)
    assert "minimum" not in dict(result.steps)


def test_one_point_of_resistance_short_of_immunity_still_takes_the_minimum():
    state = world({"attack": 1}, {"resistances": {"fire": 99}})
    result = damage(state, power=100, element="fire")
    assert (result.amount, result.immune) == (1, False)


def test_immunity_from_the_resistance_counts_only_for_that_element():
    state = world(b_stats={"resistances": {"fire": 100}})
    assert damage(state, power=100, element="fire").immune is True
    assert damage(state, power=100).immune is False
