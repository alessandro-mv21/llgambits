"""Statuses: applying, re-applying, groups, charges, removal and the cap on hit points."""

import pytest

from src.engine.effects.statuses import cap_hp, drop_status
from src.engine.effects.turn import TickStatuses
from src.engine.events import EventKind
from src.engine.state import StatusInstance
from tests.engine.helpers import (
    do,
    events_of,
    make_battle,
    make_catalog,
    reaction,
    say,
    scenario,
    to,
    unit,
)

STATUSES = [
    {"id": "poison", "name": "Poison"},
    {"id": "burn", "name": "Burn"},
    {"id": "shield", "name": "Shield", "charges": 3},
    {"id": "offensive", "name": "Offensive", "group": "stance"},
    {"id": "defensive", "name": "Defensive", "group": "stance"},
    {"id": "neutral", "name": "Neutral", "group": "stance"},
    {"id": "haste", "name": "Haste", "group": "tempo"},
    {
        "id": "big",
        "name": "Big",
        "group": "form",
        "modifiers": [{"stat": "max_hp", "op": "add", "value": 20}],
    },
    {
        "id": "small",
        "name": "Small",
        "group": "form",
        "modifiers": [{"stat": "max_hp", "op": "add", "value": -50}],
    },
    {
        "id": "sturdy",
        "name": "Sturdy",
        "modifiers": [{"stat": "max_hp", "op": "add", "value": 20}],
    },
    {
        "id": "bulwark",
        "name": "Bulwark",
        "charges": 2,
        "modifiers": [{"stat": "max_hp", "op": "add", "value": 20}],
    },
    {
        "id": "echo",
        "name": "Echo",
        "reactions": [
            reaction(
                {"event": "status_applied", "role": "subject"}, to(None, say("echo"))
            )
        ],
    },
    {
        "id": "frail",
        "name": "Frail",
        "modifiers": [{"stat": "max_hp", "op": "add", "value": -50}],
    },
    {
        "id": "mark",
        "name": "Mark",
        "reactions": [
            reaction(
                {"event": "damage", "role": "subject"},
                to("bearer", {"type": "remove_status", "status": "mark"}),
            )
        ],
    },
    {
        "id": "warden",
        "name": "Warden",
        "reactions": [
            reaction(
                {"event": "damage", "role": "subject"},
                to("bearer", {"type": "remove_status", "status": "frail"}),
            )
        ],
    },
]


def fight():
    """a against b, who has 60 maximum hit points and 30 now."""
    return make_battle(
        make_catalog(
            statuses=STATUSES,
            scenario=scenario(
                unit("a"),
                unit("b", team="opponent", at=(1, 0), stats={"max_hp": 60}, hp=30),
            ),
        )
    )


def apply_status(battle, status, turns=None, source="a", **fields):
    effect = {"type": "apply_status", "status": status, "turns": turns} | fields
    do(battle, effect, source=source)


def held(battle):
    """(status, turns, charges) of the statuses of b, in order."""
    return [(s.status, s.turns, s.charges) for s in battle.state.units["b"].statuses]


def removed(battle):
    return [
        (e.data["status"], e.data["reason"])
        for e in events_of(battle, EventKind.STATUS_REMOVED)
    ]


def kinds(battle):
    return [e.kind.value for e in battle.state.log]


# A status that the unit does not have yet.


def test_a_new_status_goes_last_with_the_next_number_and_the_effect_it_was_born_in():
    battle = fight()
    apply_status(battle, "poison", 3)
    apply_status(battle, "poison", 3)  # again: an effect, but no new instance
    apply_status(battle, "burn", None)
    first, second = battle.state.units["b"].statuses
    assert [(s.status, s.source, s.turns) for s in (first, second)] == [
        ("poison", "a", 3),
        ("burn", "a", None),
    ]
    assert (first.number, second.number) == (1, 2)
    assert (first.born, second.born) == (1, 3)


def test_the_event_of_a_new_status_tells_who_gave_it_and_how_long_it_lasts():
    battle = fight()
    apply_status(battle, "shield", 4, charges=2)
    [event] = events_of(battle, EventKind.STATUS_APPLIED)
    assert (event.cause, event.subject) == ("a", "b")
    assert dict(event.data) == {"status": "shield", "turns": 4, "charges": 2}


def test_a_status_without_a_source_has_no_cause():
    battle = fight()
    apply_status(battle, "poison", 1, source=None)
    assert events_of(battle, EventKind.STATUS_APPLIED)[0].cause is None
    assert battle.state.units["b"].statuses[0].source is None


@pytest.mark.parametrize(
    ("given", "charges"), [(None, 1), (1, 1), (2, 2), (3, 3), (7, 3)]
)
def test_a_status_with_charges_starts_with_those_given_or_one_up_to_its_maximum(
    given, charges
):
    battle = fight()
    apply_status(battle, "shield", None, charges=given)
    assert held(battle) == [("shield", None, charges)]
    assert events_of(battle, EventKind.STATUS_APPLIED)[0].data["charges"] == charges


def test_a_status_without_charges_has_none():
    battle = fight()
    apply_status(battle, "poison", 2)
    assert held(battle) == [("poison", 2, None)]
    assert events_of(battle, EventKind.STATUS_APPLIED)[0].data["charges"] is None


def test_the_bearer_does_not_hear_the_application_that_created_it():
    battle = fight()
    apply_status(battle, "echo", None)
    assert kinds(battle) == ["status_applied"]
    apply_status(battle, "echo", None)
    # Applied again, the status is the bearer of a reaction that hears it.
    assert kinds(battle) == [
        "status_applied",
        "status_applied",
        "reaction_fired",
        "dialogue",
    ]


# A status that the unit already has.


@pytest.mark.parametrize(
    ("before", "given", "after"),
    [
        (1, 2, 2),
        (2, 1, 2),
        (2, 2, 2),
        (3, 1, 3),
        (None, 5, None),
        (5, None, None),
        (None, None, None),
    ],
)
def test_applying_again_keeps_the_longer_duration_and_permanent_wins(
    before, given, after
):
    battle = fight()
    apply_status(battle, "poison", before)
    apply_status(battle, "poison", given)
    assert held(battle) == [("poison", after, None)]
    assert events_of(battle, EventKind.STATUS_APPLIED)[1].data["turns"] == after


@pytest.mark.parametrize(
    ("before", "given", "after"),
    [(1, 1, 2), (1, 2, 3), (2, 2, 3), (3, 1, 3), (2, 1, 3), (1, None, 2)],
)
def test_applying_again_adds_the_charges_up_to_the_maximum(before, given, after):
    battle = fight()
    apply_status(battle, "shield", 2, charges=before)
    apply_status(battle, "shield", 2, charges=given)
    assert held(battle) == [("shield", 2, after)]
    assert events_of(battle, EventKind.STATUS_APPLIED)[1].data["charges"] == after


def test_applying_again_keeps_the_instance_its_place_and_gives_it_the_new_source():
    battle = fight()
    apply_status(battle, "poison", 1, source="a")
    apply_status(battle, "burn", 1, source="a")
    original = battle.state.units["b"].statuses[0]
    apply_status(battle, "poison", 2, source="b")
    again = battle.state.units["b"].statuses
    assert again[0] is original
    assert [(s.status, s.source, s.number, s.born) for s in again] == [
        ("poison", "b", 1, 1),
        ("burn", "a", 2, 2),
    ]
    assert events_of(battle, EventKind.STATUS_APPLIED)[2].cause == "b"


# Groups.


def test_a_status_takes_the_place_of_the_other_statuses_of_its_group():
    battle = fight()
    apply_status(battle, "offensive", None)
    apply_status(battle, "defensive", 3)
    assert held(battle) == [("defensive", 3, None)]
    assert kinds(battle) == [
        "status_applied",
        "status_removed",
        "status_applied",
    ]
    assert removed(battle) == [("offensive", "replaced")]


def test_the_statuses_replaced_go_in_the_order_they_were_applied_and_before_the_new_one():
    battle = fight()
    unit_b = battle.state.units["b"]
    unit_b.statuses = [
        StatusInstance("poison", "a", None, None, 1, 0),
        StatusInstance("defensive", "a", None, None, 2, 0),
        StatusInstance("offensive", "a", None, None, 3, 0),
        StatusInstance("haste", "a", None, None, 4, 0),
    ]
    apply_status(battle, "neutral", 2)
    assert [(e.kind.value, e.data["status"]) for e in battle.state.log] == [
        ("status_removed", "defensive"),
        ("status_removed", "offensive"),
        ("status_applied", "neutral"),
    ]
    assert [s.status for s in unit_b.statuses] == ["poison", "haste", "neutral"]


def test_applying_the_same_status_of_a_group_again_replaces_nothing():
    battle = fight()
    apply_status(battle, "offensive", 1)
    apply_status(battle, "offensive", 2)
    assert held(battle) == [("offensive", 2, None)]
    assert removed(battle) == []


def test_statuses_without_a_group_never_replace_each_other():
    battle = fight()
    apply_status(battle, "poison", 1)
    apply_status(battle, "burn", 1)
    assert held(battle) == [("poison", 1, None), ("burn", 1, None)]
    assert removed(battle) == []


# Removing a status.


def test_removing_a_status_takes_it_away_with_the_reason_removed():
    battle = fight()
    apply_status(battle, "poison", 2)
    apply_status(battle, "burn", 2)
    do(battle, {"type": "remove_status", "status": "poison"}, source="a")
    assert held(battle) == [("burn", 2, None)]
    [event] = events_of(battle, EventKind.STATUS_REMOVED)
    assert (event.cause, event.subject) == (None, "b")
    assert dict(event.data) == {"status": "poison", "reason": "removed"}


def test_removing_a_status_the_unit_does_not_have_does_nothing():
    battle = fight()
    apply_status(battle, "poison", 2)
    before = len(battle.state.log)
    do(battle, {"type": "remove_status", "status": "burn"})
    assert len(battle.state.log) == before


def test_a_status_removed_by_its_own_reaction_is_consumed():
    battle = fight()
    apply_status(battle, "mark", None)
    do(battle, {"type": "damage", "max_hp_percent": 1})
    assert removed(battle) == [("mark", "consumed")]
    assert held(battle) == []


def test_a_status_removed_by_the_reaction_of_another_status_is_only_removed():
    battle = fight()
    apply_status(battle, "frail", None)
    apply_status(battle, "warden", None)
    do(battle, {"type": "damage", "max_hp_percent": 1})
    assert removed(battle) == [("frail", "removed")]
    assert held(battle) == [("warden", None, None)]


# Removing charges.


@pytest.mark.parametrize(("amount", "left"), [(1, 2), (2, 1)])
def test_taking_some_charges_leaves_the_status_with_the_rest(amount, left):
    battle = fight()
    apply_status(battle, "shield", 2, charges=3)
    do(battle, {"type": "remove_charges", "status": "shield", "amount": amount})
    assert held(battle) == [("shield", 2, left)]
    [event] = events_of(battle, EventKind.CHARGES_CHANGED)
    assert (event.cause, event.subject) == (None, "b")
    assert dict(event.data) == {"status": "shield", "before": 3, "after": left}
    assert removed(battle) == []


@pytest.mark.parametrize(("charges", "amount"), [(3, 3), (3, 4), (3, 50), (1, 1)])
def test_taking_all_the_charges_or_more_removes_the_status(charges, amount):
    battle = fight()
    apply_status(battle, "shield", None, charges=charges)
    do(battle, {"type": "remove_charges", "status": "shield", "amount": amount})
    assert held(battle) == []
    [event] = events_of(battle, EventKind.CHARGES_CHANGED)
    assert (event.data["before"], event.data["after"]) == (charges, 0)
    assert kinds(battle)[-2:] == ["charges_changed", "status_removed"]
    assert removed(battle) == [("shield", "no_charges")]


def test_taking_charges_from_a_status_the_unit_does_not_have_does_nothing():
    battle = fight()
    do(battle, {"type": "remove_charges", "status": "shield", "amount": 1})
    assert battle.state.log == []


# Hit points above the maximum.


def test_a_status_that_lowers_the_maximum_cuts_the_hit_points_after_it_is_applied():
    battle = fight()
    battle.state.units["b"].hp = 60
    apply_status(battle, "frail", 2)
    assert kinds(battle) == ["status_applied", "hp_capped"]
    [capped] = events_of(battle, EventKind.HP_CAPPED)
    assert (capped.cause, capped.subject) == (None, "b")
    assert dict(capped.data) == {"amount": 50, "hp": 10}
    assert battle.state.units["b"].hp == 10


@pytest.mark.parametrize(("hp", "amount"), [(11, 1), (10, 0), (9, 0)])
def test_the_cap_is_only_for_hit_points_above_the_maximum(hp, amount):
    """Frail leaves 10 maximum hit points."""
    battle = fight()
    battle.state.units["b"].hp = hp
    apply_status(battle, "frail", 2)
    capped = events_of(battle, EventKind.HP_CAPPED)
    assert [e.data["amount"] for e in capped] == ([amount] if amount else [])
    assert battle.state.units["b"].hp == min(hp, 10)


def test_taking_away_a_status_that_raised_the_maximum_cuts_the_hit_points():
    battle = fight()
    apply_status(battle, "sturdy", None)
    battle.state.units["b"].hp = 80
    do(battle, {"type": "remove_status", "status": "sturdy"})
    assert kinds(battle)[-2:] == ["status_removed", "hp_capped"]
    assert dict(events_of(battle, EventKind.HP_CAPPED)[0].data) == {
        "amount": 20,
        "hp": 60,
    }


def test_the_hit_points_are_cut_after_the_group_is_replaced_and_the_new_status_applied():
    battle = fight()
    apply_status(battle, "big", None)
    battle.state.units["b"].hp = 80
    apply_status(battle, "small", None)
    assert kinds(battle) == [
        "status_applied",
        "status_removed",
        "status_applied",
        "hp_capped",
    ]
    assert dict(events_of(battle, EventKind.HP_CAPPED)[0].data) == {
        "amount": 70,
        "hp": 10,
    }


def test_losing_the_last_charge_of_a_status_that_raised_the_maximum_cuts_the_hit_points():
    battle = fight()
    apply_status(battle, "bulwark", None, charges=2)
    battle.state.units["b"].hp = 80
    do(battle, {"type": "remove_charges", "status": "bulwark", "amount": 2})
    assert kinds(battle)[-3:] == ["charges_changed", "status_removed", "hp_capped"]
    assert battle.state.units["b"].hp == 60


def test_a_status_that_runs_out_and_raised_the_maximum_cuts_the_hit_points():
    battle = fight()
    apply_status(battle, "sturdy", 1)
    battle.state.units["b"].hp = 80
    battle.drain([TickStatuses("b")])
    assert kinds(battle)[-2:] == ["status_removed", "hp_capped"]
    assert battle.state.units["b"].hp == 60


def test_cap_hp_returns_the_event_without_logging_it():
    battle = fight()
    state = battle.state
    assert cap_hp(state, "b") == []
    state.units["b"].hp = 61
    [event] = cap_hp(state, "b")
    assert (event.kind, dict(event.data)) == (
        EventKind.HP_CAPPED,
        {"amount": 1, "hp": 60},
    )
    assert state.log == []
    assert cap_hp(state, "b") == []


# The helper that every removal goes through.


def test_dropping_a_status_takes_that_instance_and_says_why():
    battle = fight()
    apply_status(battle, "poison", 2)
    apply_status(battle, "burn", 2)
    apply_status(battle, "haste", 2)
    unit_b = battle.state.units["b"]
    [event] = drop_status(battle.state, "b", unit_b.statuses[1], "expired")
    assert [s.status for s in unit_b.statuses] == ["poison", "haste"]
    assert (event.kind, event.cause, event.subject) == (
        EventKind.STATUS_REMOVED,
        None,
        "b",
    )
    assert dict(event.data) == {"status": "burn", "reason": "expired"}
    assert not events_of(battle, EventKind.STATUS_REMOVED)
