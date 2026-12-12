from src.engine.defs.base import UnitStatus
from src.engine.state import ChargeEntry, StatusInstance
from src.engine.timeline import Racer, forecast, next_entry, next_racer, racers, wait
from tests.engine.helpers import make_catalog, make_state, scenario, unit


def turn(key, readiness, speed, order=0):
    return Racer(key, readiness, speed, False, order)


def charge(number, readiness, speed):
    return Racer(f"charge:{number}", readiness, speed, True, number)


def test_waits():
    assert (wait(0, 80), wait(300, 60), wait(-500, 100)) == (13, 12, 15)
    assert (wait(1000, 0), wait(1200, 50), wait(999, 0)) == (0, 0, None)


def test_wait_rounds_up_only_when_not_exact():
    assert (wait(0, 100), wait(1, 100), wait(0, 1000), wait(0, 1)) == (10, 10, 1, 1000)


def test_example_1_delay_and_slow():
    assert next_racer([turn("ali", 0, 100), turn("boss", 0, 80, 1)]) == (10, "ali")
    assert next_racer([turn("ali", 0, 100), turn("boss", 300, 60, 1)]) == (10, "ali")
    assert next_racer([turn("ali", 0, 100), turn("boss", 900, 60, 1)]) == (2, "boss")


def test_example_2_a_charge():
    racers = [
        turn("ali", 0, 100),
        turn("boss", 500, 100, 1),
        Racer("charge:1", 0, 50, True, 1),
    ]
    assert forecast(racers, extra=[], count=5) == [
        "boss",
        "ali",
        "boss",
        "charge:1",
        "ali",
    ]
    assert forecast(racers, extra=["ali"], count=3) == ["ali", "boss", "ali"]


def test_ties():
    assert next_racer([turn("a", 1000, 100), Racer("c", 1000, 50, True, 3)]) == (0, "c")
    assert next_racer([turn("a", 1000, 100), turn("b", 1050, 100, 1)]) == (0, "b")
    assert next_racer([turn("a", 900, 100), turn("b", 950, 50, 1)]) == (1, "a")
    assert next_racer([turn("a", 1000, 100, 1), turn("b", 1000, 100, 0)]) == (0, "b")
    assert next_racer(
        [Racer("charge:5", 1000, 50, True, 5), Racer("charge:2", 1000, 50, True, 2)]
    ) == (0, "charge:2")


def test_speed_zero():
    assert next_racer([turn("a", 1000, 0)]) == (0, "a")
    assert next_racer([turn("a", 0, 0)]) is None
    assert forecast([turn("a", 0, 0)], extra=[], count=3) == []


def test_no_racers():
    assert next_racer([]) is None
    assert forecast([], extra=[], count=3) == []


def test_charge_goes_before_turns_even_when_slower_and_less_ready():
    assert next_racer([turn("a", 1200, 100), charge(1, 1000, 10)]) == (0, "charge:1")


def test_an_unready_charge_does_not_go_before_a_ready_turn():
    assert next_racer([turn("a", 1000, 100), charge(1, 0, 50)]) == (0, "a")
    assert next_racer([charge(1, 0, 50), turn("a", 1000, 100)]) == (0, "a")
    # Just below the threshold: 960 + 50 * 0 is not ready (its wait is 1).
    assert next_racer([turn("a", 1000, 100), charge(1, 960, 50)]) == (0, "a")
    # One point below the threshold is still not ready (wait ceil(1 / 50) = 1).
    assert next_racer([turn("a", 1000, 100), charge(1, 999, 50)]) == (0, "a")


def test_readiness_decides_before_speed_and_order():
    assert next_racer([turn("a", 1000, 100, 0), turn("b", 1100, 10, 1)]) == (0, "b")


def test_speed_decides_before_order():
    assert next_racer([turn("a", 950, 50, 0), turn("b", 900, 100, 1)]) == (1, "b")


def test_order_ignores_the_position_in_the_list():
    racers = [
        turn("late", 1000, 100, 2),
        turn("early", 1000, 100, 0),
        turn("mid", 1000, 100, 1),
    ]
    assert next_racer(racers) == (0, "early")


def test_ties_are_compared_after_advancing():
    # Before advancing, b has the higher readiness; after 1 unit both are at 1000.
    assert next_racer([turn("a", 900, 100, 1), turn("b", 950, 50, 0)]) == (1, "a")
    # Before advancing a is ahead; after 1 unit a has 1000 and b has 1100.
    assert next_racer([turn("a", 950, 50, 0), turn("b", 900, 200, 1)]) == (1, "b")


def test_delta_is_the_smallest_finite_wait():
    assert next_racer([turn("a", 0, 0), turn("b", 0, 100, 1)]) == (10, "b")
    assert next_racer(
        [turn("a", 0, 100), turn("b", 0, 0, 1), turn("c", 500, 100, 2)]
    ) == (5, "c")


def test_a_ready_unit_with_speed_zero_stays_ready():
    assert next_racer([turn("a", 1000, 0), turn("b", 0, 100, 1)]) == (0, "a")
    assert next_racer([turn("b", 0, 100, 1), turn("a", 1500, 0)]) == (0, "a")


def test_negative_readiness_needs_more_time():
    assert next_racer([turn("a", -500, 100), turn("b", 0, 80, 1)]) == (13, "b")
    assert next_racer([turn("a", -500, 100), turn("b", 0, 200, 1)]) == (5, "b")


def test_forecast_keeps_the_excess_readiness_of_a_turn():
    racers = [turn("a", 1500, 100), turn("b", 300, 100, 1)]
    assert forecast(racers, extra=[], count=3) == ["a", "a", "b"]


def test_forecast_subtracts_exactly_the_threshold():
    # a acts at 1000 and drops to 0; at t=10 both are at 1000 and order decides
    # for b. Leaving a single point of excess on a would give the tie to a.
    racers = [turn("a", 1000, 100, 1), turn("b", 0, 100, 0)]
    assert forecast(racers, extra=[], count=2) == ["a", "b"]


def test_forecast_removes_a_resolved_charge():
    racers = [turn("a", 0, 100), charge(1, 1000, 50)]
    assert forecast(racers, extra=[], count=3) == ["charge:1", "a", "a"]


def test_forecast_puts_extra_turns_first_in_order():
    racers = [turn("ali", 1000, 100), turn("boss", 0, 100, 1)]
    assert forecast(racers, extra=["boss", "ali"], count=4) == [
        "boss",
        "ali",
        "ali",
        "ali",
    ]
    assert forecast(racers, extra=["boss", "ali"], count=1) == ["boss"]
    assert forecast(racers, extra=["boss", "ali"], count=0) == []


def test_extra_turns_do_not_change_readiness():
    racers = [turn("ali", 0, 100), turn("boss", 500, 100, 1)]
    assert forecast(racers, extra=["boss"], count=3) == ["boss", "boss", "ali"]


def test_forecast_leaves_the_racers_alone():
    racers = [turn("a", 0, 100), charge(1, 0, 50)]
    forecast(racers, extra=[], count=6)
    assert racers == [turn("a", 0, 100), charge(1, 0, 50)]


def test_forecast_stops_when_nobody_can_act():
    racers = [turn("a", 1000, 0), turn("b", 0, 0, 1)]
    assert forecast(racers, extra=[], count=4) == ["a"]


SLOW = {
    "id": "slow",
    "name": "Slow",
    "modifiers": [{"stat": "speed", "op": "mul", "value": 50}],
}


def state_of(*units, **fields):
    return make_state(
        make_catalog(statuses=[SLOW], scenario=scenario(*units, **fields))
    )


def test_the_racers_of_a_battle_are_the_fighting_units_and_the_charges():
    state = state_of(
        unit("a", stats={"speed": 100}),
        unit("b", team="opponent", at=(2, 0), stats={"speed": 80}, readiness=300),
        unit("c", at=(1, 1), stats={"speed": 60}),
        unit("d", team="opponent", at=(3, 1), stats={"speed": 40}),
        unit("e", at=(1, 2), stats={"speed": 30}),
    )
    state.units["a"].statuses.append(StatusInstance("slow", None, None, None, 1, 0))
    state.units["c"].unit_state = UnitStatus.KO
    state.units["d"].unit_state = UnitStatus.EXITED
    state.units["e"].hp = 0
    state.timeline.charges += [
        ChargeEntry(9, "b", "slash", None, "a", 70, 100),
        ChargeEntry(4, "a", "slash", None, "b", 20, 600),
    ]
    assert racers(state) == [
        Racer("a", 0, 50, False, 0),
        Racer("b", 300, 80, False, 1),
        Racer("charge:9", 100, 70, True, 9),
        Racer("charge:4", 600, 20, True, 4),
    ]


def test_the_next_entry_is_the_next_racer_of_the_battle_and_changes_nothing():
    state = state_of(
        unit("a"), unit("b", team="opponent", at=(2, 0), stats={"speed": 80})
    )
    state.timeline.readiness["b"] = 800
    assert next_entry(state) == (3, "b")
    assert state.timeline.readiness == {"a": 0, "b": 800}


def test_ready_units_go_in_the_order_of_the_scenario_whatever_the_order_of_the_timeline():
    state = state_of(
        unit("a"), unit("b", team="opponent", at=(2, 0)), unit("c", at=(1, 1))
    )
    state.timeline.readiness = {"c": 1000, "b": 1000, "a": 1000}
    assert next_entry(state) == (0, "a")


def test_the_next_entry_starts_with_the_first_extra_turn_of_a_unit_that_fights():
    state = state_of(
        unit("a"), unit("b", team="opponent", at=(2, 0)), unit("c", at=(1, 1))
    )
    state.units["b"].unit_state = UnitStatus.KO
    state.timeline.extra = ["b", "c", "a"]
    state.timeline.readiness["a"] = 1000
    assert next_entry(state) == (0, "c")
    assert state.timeline.extra == ["b", "c", "a"]
    state.timeline.extra = ["b"]
    assert next_entry(state) == (0, "a")


def test_nothing_comes_next_when_nobody_can_act():
    state = state_of(
        unit("a", stats={"speed": 0}), unit("b", team="opponent", at=(2, 0))
    )
    state.units["b"].hp = 0
    assert next_entry(state) is None
