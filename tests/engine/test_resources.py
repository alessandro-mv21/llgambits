"""Resources: gaining, losing and setting them, always between 0 and the maximum."""

import pytest

from src.engine.effects.resources import set_resource_value
from src.engine.events import EventKind
from tests.engine.helpers import (
    do,
    events_of,
    make_battle,
    make_catalog,
    scenario,
    unit,
)

AP = {"id": "ap", "name": "AP", "max": 5, "start": 3, "per_turn": 0}
MOOD = {"id": "mood", "name": "Mood", "max": 4, "start": 0, "per_turn": 0}


def fight():
    """b has 3 of 5 AP; a has no AP and 0 of 4 mood."""
    return make_battle(
        make_catalog(
            resources=[AP, MOOD],
            scenario=scenario(
                unit("a", resources={"mood": {}}),
                unit("b", team="opponent", at=(1, 0), resources={"ap": {}}),
            ),
        )
    )


def values(battle, unit_id="b"):
    return {k: r.value for k, r in battle.state.units[unit_id].resources.items()}


def changes(battle):
    return [
        (e.data["before"], e.data["after"], e.data["reason"])
        for e in events_of(battle, EventKind.RESOURCE_CHANGED)
    ]


@pytest.mark.parametrize(
    ("amount", "after"), [(1, 4), (2, 5), (3, 5), (100, 5)], ids=str
)
def test_gaining_stops_at_the_maximum(amount, after):
    battle = fight()
    do(battle, {"type": "gain_resource", "resource": "ap", "amount": amount})
    assert values(battle) == {"ap": after}
    assert changes(battle) == [(3, after, "gain")]


@pytest.mark.parametrize(
    ("amount", "after"), [(1, 2), (3, 0), (4, 0), (100, 0)], ids=str
)
def test_losing_stops_at_zero(amount, after):
    battle = fight()
    do(battle, {"type": "lose_resource", "resource": "ap", "amount": amount})
    assert values(battle) == {"ap": after}
    assert changes(battle) == [(3, after, "loss")]


@pytest.mark.parametrize(
    ("value", "after"), [(0, 0), (4, 4), (5, 5), (6, 5), (99, 5)], ids=str
)
def test_setting_stops_at_the_maximum(value, after):
    battle = fight()
    do(battle, {"type": "set_resource", "resource": "ap", "value": value})
    assert values(battle) == {"ap": after}
    assert changes(battle) == [(3, after, "set")]


@pytest.mark.parametrize(
    ("data", "held"),
    [
        ({"type": "set_resource", "resource": "ap", "value": 3}, 3),
        ({"type": "set_resource", "resource": "ap", "value": 9}, 5),
        ({"type": "gain_resource", "resource": "ap", "amount": 1}, 5),
        ({"type": "lose_resource", "resource": "ap", "amount": 1}, 0),
    ],
    ids=["same value", "set above the maximum", "gain at the maximum", "loss at zero"],
)
def test_no_event_when_the_value_does_not_change(data, held):
    battle = fight()
    battle.state.units["b"].resources["ap"].value = held
    do(battle, data)
    assert battle.state.log == []
    assert values(battle) == {"ap": held}


def test_the_event_names_the_unit_the_resource_and_who_caused_it():
    battle = fight()
    do(battle, {"type": "gain_resource", "resource": "ap", "amount": 1}, source="a")
    [event] = events_of(battle, EventKind.RESOURCE_CHANGED)
    assert (event.cause, event.subject) == ("a", "b")
    assert dict(event.data) == {
        "resource": "ap",
        "before": 3,
        "after": 4,
        "reason": "gain",
    }


def test_without_a_source_the_event_has_no_cause():
    battle = fight()
    do(battle, {"type": "lose_resource", "resource": "ap", "amount": 1}, source=None)
    assert events_of(battle, EventKind.RESOURCE_CHANGED)[0].cause is None


@pytest.mark.parametrize(
    "data",
    [
        {"type": "gain_resource", "resource": "mood", "amount": 1},
        {"type": "lose_resource", "resource": "mood", "amount": 1},
        {"type": "set_resource", "resource": "mood", "value": 2},
    ],
    ids=lambda data: data["type"],
)
def test_a_resource_the_unit_does_not_have_is_left_alone(data):
    battle = fight()
    do(battle, data)
    assert battle.state.log == []
    assert values(battle) == {"ap": 3}


def test_an_effect_changes_the_resources_of_its_recipient_only():
    battle = fight()
    do(battle, {"type": "gain_resource", "resource": "mood", "amount": 2}, "a")
    assert (values(battle, "a"), values(battle, "b")) == ({"mood": 2}, {"ap": 3})
    assert events_of(battle, EventKind.RESOURCE_CHANGED)[0].subject == "a"


def test_the_helper_keeps_the_value_between_zero_and_the_maximum():
    battle = fight()
    state = battle.state
    assert set_resource_value(state, "b", "ap", -4, "cost", "a")[0].data["after"] == 0
    assert set_resource_value(state, "b", "ap", 9, "recovery", None)[0].data == {
        "resource": "ap",
        "before": 0,
        "after": 5,
        "reason": "recovery",
    }


def test_the_helper_changes_the_value_and_returns_events_without_logging_them():
    battle = fight()
    [event] = set_resource_value(battle.state, "b", "ap", 1, "cost", "a")
    assert (event.kind, event.cause, event.subject) == (
        EventKind.RESOURCE_CHANGED,
        "a",
        "b",
    )
    assert battle.state.units["b"].resources["ap"].value == 1
    assert battle.state.log == []
    assert set_resource_value(battle.state, "b", "ap", 1, "cost", "a") == []
