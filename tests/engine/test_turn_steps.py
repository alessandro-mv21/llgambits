"""The steps of a turn: its start, the skipped turn, the statuses and its end."""

import pytest

from src.engine.defs.base import Facing, UnitStatus
from src.engine.effects.turn import CheckSkip, CloseTurn, StartTurn
from src.engine.events import LOG_ONLY, EventKind
from src.engine.state import StatusInstance, Turn, ZoneInstance
from tests.engine.helpers import (
    make_battle,
    make_catalog,
    reaction,
    say,
    scenario,
    seen,
    to,
    unit,
)

RESOURCES = [
    {"id": "ap", "name": "AP", "max": 3, "start": 0, "per_turn": 1, "all_units": True},
    {"id": "mp", "name": "MP", "max": 5, "start": 4, "per_turn": 2, "all_units": True},
    {
        "id": "full",
        "name": "Full",
        "max": 2,
        "start": 2,
        "per_turn": 1,
        "all_units": True,
    },
    {
        "id": "still",
        "name": "Still",
        "max": 4,
        "start": 1,
        "per_turn": 0,
        "all_units": True,
    },
]
STATUSES = [
    {"id": "stun", "name": "Stun", "skips_turn": True},
    {"id": "freeze", "name": "Freeze", "skips_turn": True},
    {"id": "poison", "name": "Poison"},
    {"id": "haste", "name": "Haste"},
    {"id": "regen", "name": "Regen"},
]
ZONES = [{"id": "mud", "name": "Mud"}, {"id": "fire", "name": "Fire"}]


def world(*more, **fields):
    return make_battle(
        make_catalog(
            resources=RESOURCES,
            statuses=STATUSES,
            zones=ZONES,
            scenario=scenario(
                unit("a"), unit("b", team="opponent", at=(2, 0)), *more, **fields
            ),
        )
    )


def status(name, turns, number):
    return StatusInstance(name, None, turns, None, number, 0)


def logged(fight, start=0):
    """Kind, subject and data of the events from index `start` of the log."""
    return [
        (e.kind.value, e.subject, dict(e.data))
        for e in fight.state.log[start:]
        if e.kind not in LOG_ONLY
    ]


def test_a_turn_starts_in_the_order_of_the_rules():
    fight = world()
    state = fight.state
    state.timeline.readiness["a"] = 1250
    state.battle_turns, state.units["a"].turns = 4, 2
    state.fired_this_turn = {"somebody"}
    state.zones = {
        (2, 3): ZoneInstance("mud", (2, 3), None, 2, 1, 0),
        (4, 1): ZoneInstance("fire", (4, 1), "b", 1, 2, 0),
        (0, 3): ZoneInstance("mud", (0, 3), None, 1, 3, 0),
        (1, 1): ZoneInstance("fire", (1, 1), None, None, 4, 0),
    }
    fight.drain([StartTurn("a", False)])
    assert logged(fight) == [
        ("zone_removed", None, {"zone": "fire", "cell": (4, 1), "reason": "expired"}),
        ("zone_removed", None, {"zone": "mud", "cell": (0, 3), "reason": "expired"}),
        (
            "resource_changed",
            "a",
            {"resource": "ap", "before": 0, "after": 1, "reason": "recovery"},
        ),
        (
            "resource_changed",
            "a",
            {"resource": "mp", "before": 4, "after": 5, "reason": "recovery"},
        ),
        (
            "turn_started",
            "a",
            {"battle_turns": 5, "unit_turns": 3, "extra": False},
        ),
    ]
    assert state.timeline.readiness["a"] == 250
    assert (state.battle_turns, state.units["a"].turns) == (5, 3)
    assert state.fired_this_turn == set()
    assert {cell: zone.turns for cell, zone in state.zones.items()} == {
        (2, 3): 1,
        (1, 1): None,
    }
    assert {r: v.value for r, v in state.units["a"].resources.items()} == {
        "ap": 1,
        "mp": 5,
        "full": 2,
        "still": 1,
    }
    assert state.turn == Turn(number=5, unit="a", extra=False)


def test_an_extra_turn_starts_the_same_way_except_for_the_readiness():
    fight = world()
    state = fight.state
    state.timeline.readiness["a"] = 1250
    state.zones = {(2, 3): ZoneInstance("mud", (2, 3), None, 1, 1, 0)}
    fight.drain([StartTurn("a", True)])
    assert state.timeline.readiness["a"] == 1250
    assert [kind for kind, _, _ in logged(fight)] == [
        "zone_removed",
        "resource_changed",
        "resource_changed",
        "turn_started",
    ]
    assert logged(fight)[-1][2] == {"battle_turns": 1, "unit_turns": 1, "extra": True}
    assert state.turn == Turn(number=1, unit="a", extra=True)


def test_the_limits_once_per_turn_are_cleared_before_the_reactions_to_the_start():
    fight = world(
        direction=[
            reaction("turn_started", to(None, say("new turn")), limit="once_per_turn")
        ]
    )
    fight.start()
    fight.drain([CloseTurn()])
    fight.consequences()
    said = [e for e in fight.state.log if e.kind == EventKind.DIALOGUE]
    assert len(said) == 2


def skipping(fight, *statuses):
    fight.start()
    fight.state.units["a"].statuses = list(statuses)
    mark = len(fight.state.log)
    fight.drain([CheckSkip("a")])
    return logged(fight, mark)


def test_the_first_status_that_skips_the_turn_is_the_one_named_before_the_count():
    fight = world()
    events = skipping(
        fight, status("poison", 3, 1), status("freeze", 2, 2), status("stun", 1, 3)
    )
    assert events == [
        ("turn_skipped", "a", {"status": "freeze"}),
        ("status_removed", "a", {"status": "stun", "reason": "expired"}),
    ]
    assert fight.state.turn.skipped
    assert [(s.status, s.turns) for s in fight.state.units["a"].statuses] == [
        ("poison", 2),
        ("freeze", 1),
    ]


def test_a_turn_is_not_skipped_without_a_status_that_says_so():
    fight = world()
    assert skipping(fight, status("poison", 3, 1), status("haste", 2, 2)) == []
    assert not fight.state.turn.skipped


@pytest.mark.parametrize("state", [UnitStatus.KO, UnitStatus.EXITED])
def test_a_unit_that_no_longer_fights_neither_skips_nor_counts_its_statuses(state):
    fight = world()
    fight.start()
    unit_a = fight.state.units["a"]
    unit_a.statuses = [status("stun", 1, 1), status("poison", 3, 2)]
    unit_a.unit_state = state
    mark = len(fight.state.log)
    fight.drain([CheckSkip("a")])
    assert fight.state.log[mark:] == []
    assert not fight.state.turn.skipped
    assert [s.turns for s in unit_a.statuses] == [1, 3]


def test_statuses_count_one_turn_and_those_that_reach_zero_are_removed_in_order():
    fight = world()
    fight.start()
    fight.state.units["b"].statuses = [status("poison", 1, 9)]
    fight.state.units["a"].statuses = [
        status("poison", 3, 1),
        status("haste", 1, 2),
        status("regen", None, 3),
        status("stun", 1, 4),
        status("freeze", 2, 5),
    ]
    mark = len(fight.state.log)
    fight.drain([CheckSkip("a")])
    assert logged(fight, mark) == [
        ("turn_skipped", "a", {"status": "stun"}),
        ("status_removed", "a", {"status": "haste", "reason": "expired"}),
        ("status_removed", "a", {"status": "stun", "reason": "expired"}),
    ]
    assert [(s.status, s.turns) for s in fight.state.units["a"].statuses] == [
        ("poison", 2),
        ("regen", None),
        ("freeze", 1),
    ]
    assert [(s.status, s.turns) for s in fight.state.units["b"].statuses] == [
        ("poison", 1)
    ]


def closing(fight, facing=None):
    mark = len(fight.state.log)
    fight.drain([CloseTurn(facing)])
    return logged(fight, mark)


def test_the_unit_turns_to_the_chosen_facing_before_the_turn_closes():
    fight = world()
    fight.start()
    assert fight.state.units["a"].facing == Facing.RIGHT
    assert closing(fight, Facing.DOWN) == [
        (
            "unit_turned",
            "a",
            {"before": Facing.RIGHT, "after": Facing.DOWN, "reason": "end_turn"},
        ),
        ("turn_closing", "a", {"cell": (0, 0)}),
        ("turn_ended", "a", {}),
    ]
    assert fight.state.units["a"].facing == Facing.DOWN
    assert fight.state.turn is None


@pytest.mark.parametrize("facing", [None, Facing.RIGHT])
def test_the_unit_does_not_turn_without_a_new_facing(facing):
    fight = world()
    fight.start()
    assert [kind for kind, _, _ in closing(fight, facing)] == [
        "turn_closing",
        "turn_ended",
    ]


@pytest.mark.parametrize("state", [UnitStatus.KO, UnitStatus.EXITED])
def test_a_unit_that_no_longer_fights_only_ends_its_turn(state):
    fight = world()
    fight.start()
    fight.state.units["a"].unit_state = state
    assert closing(fight, Facing.DOWN) == [("turn_ended", "a", {})]
    assert fight.state.units["a"].facing == Facing.RIGHT


def test_without_a_grid_the_turn_closes_on_no_cell():
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("a", at=None),
                unit("b", team="opponent", at=None),
                gridless=True,
            )
        )
    )
    fight.start()
    assert closing(fight)[0] == ("turn_closing", "a", {"cell": None})


def test_the_reactions_to_the_closing_come_before_the_end_of_the_turn():
    fight = world(
        direction=[
            reaction("turn_closing", to(None, say("closing"))),
            reaction("turn_ended", to(None, say("ended"))),
        ]
    )
    fight.start()
    mark = len(fight.state.log)
    fight.drain([CloseTurn()])
    assert seen(fight, mark) == [
        ("turn_closing", "a"),
        ("dialogue", None),
        ("turn_ended", "a"),
        ("dialogue", None),
    ]
