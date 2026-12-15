import pytest

from src.engine.numbers import I64_MAX, exceeds_i64, note_overflow, percent_of
from tests.engine.helpers import make_catalog, make_state, scenario, unit


def new_state():
    return make_state(make_catalog(scenario=scenario(unit("a"))))


@pytest.mark.parametrize(
    ("value", "beyond"),
    [
        (I64_MAX, False),
        (-I64_MAX, False),
        (I64_MAX + 1, True),
        (-I64_MAX - 1, True),
        (1000 * 150**8, True),
        (100**10, True),
        (0, False),
    ],
)
def test_values_beyond_64_bits_are_spotted_by_their_size_not_their_sign(value, beyond):
    assert exceeds_i64(value) is beyond


def test_the_largest_64_bit_integer_is_written_out():
    assert I64_MAX == 9223372036854775807
    assert not exceeds_i64(9223372036854775807)
    assert exceeds_i64(9223372036854775808)


def test_one_value_beyond_64_bits_among_others_is_enough_and_none_is_not_beyond():
    assert exceeds_i64(1, 2, 3, I64_MAX + 1, 5)
    assert not exceeds_i64(1, 2, I64_MAX)
    assert not exceeds_i64()


@pytest.mark.parametrize(
    ("values", "names"),
    [
        ((I64_MAX,), []),
        ((I64_MAX + 1,), ["there"]),
        ((-I64_MAX - 1,), ["there"]),
        ((1, I64_MAX + 1, 2), ["there"]),
        ((I64_MAX + 1, -I64_MAX - 1), ["there"]),
        ((), []),
    ],
)
def test_a_calculation_is_noted_once_if_any_of_its_values_is_beyond_64_bits(
    values, names
):
    state = new_state()
    note_overflow(state, "there", *values)
    assert state.overflows == names


def test_noted_calculations_pile_up_in_order_even_when_one_repeats():
    state = new_state()
    for where in ("first", "second", "first"):
        note_overflow(state, where, I64_MAX + 1)
    note_overflow(state, "fits", 1)
    assert state.overflows == ["first", "second", "first"]


@pytest.mark.parametrize(
    ("value", "percent", "result"), [(7, 150, 10), (10, 33, 3), (0, 150, 0), (99, 1, 0)]
)
def test_a_percentage_rounds_down(value, percent, result):
    state = new_state()
    assert percent_of(state, "here", value, percent) == result
    assert state.overflows == []


@pytest.mark.parametrize(
    ("value", "beyond"), [(I64_MAX // 127, False), (I64_MAX // 127 + 1, True)]
)
def test_the_product_of_a_percentage_is_checked_and_the_result_is_exact(value, beyond):
    state = new_state()
    assert percent_of(state, "here", value, 127) == value * 127 // 100
    assert state.overflows == (["here"] if beyond else [])
