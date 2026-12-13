from src.engine.constants import EFFECT_CAP
from src.engine.defs.base import Result
from src.engine.effects.life import KnockOut
from src.engine.effects.turn import CloseTurn
from src.engine.events import EventKind
from src.engine.state import ChargeEntry, Outcome, StatusInstance, Turn
from tests.engine.helpers import (
    Emit,
    enemies,
    knock_out,
    make_battle,
    make_catalog,
    reaction,
    say,
    scenario,
    seen,
    skill,
    to,
    unit,
)

AP = {"id": "ap", "name": "AP", "max": 3, "start": 0, "per_turn": 1, "all_units": True}
STUN = {"id": "stun", "name": "Stun", "skips_turn": True}
STOP = {
    "id": "stop",
    "name": "Stop",
    "modifiers": [{"stat": "speed", "op": "mul", "value": 0}],
}
WIN = {
    "id": "win",
    "result": "victory",
    "text": "Defeat b",
    "condition": {"unit_state": "ko", "of": "b"},
}
LOSE = {
    "id": "lose",
    "result": "defeat",
    "text": "Keep a",
    "condition": {"unit_state": "ko", "of": "a"},
}


def duel(*more, a_speed=100, b_speed=80, **fields):
    return make_battle(
        make_catalog(
            resources=[AP],
            skills=[skill("slash", enemies({"type": "damage", "power": 10}))],
            statuses=[STUN, STOP],
            scenario=scenario(
                unit("a", stats={"speed": a_speed}),
                unit("b", team="opponent", at=(2, 0), stats={"speed": b_speed}),
                *more,
                **fields,
            ),
        )
    )


def close(fight):
    fight.drain([CloseTurn()])
    fight.consequences()


def stunned(fight, unit_id, turns=None):
    fight.state.units[unit_id].statuses.append(
        StatusInstance("stun", None, turns, None, 50, 0)
    )


def test_start_runs_until_the_first_command():
    fight = duel()
    fight.start()
    assert seen(fight) == [
        ("battle_started", None),
        ("resource_changed", "a"),
        ("turn_started", "a"),
    ]
    assert fight.state.turn == Turn(number=1, unit="a", extra=False)
    assert fight.state.timeline.readiness == {"a": 0, "b": 800}


def test_a_skipped_turn_ends_by_itself():
    fight = duel()
    fight.start()
    fight.state.units["b"].statuses.append(StatusInstance("stun", None, 1, None, 50, 0))
    mark = len(fight.state.log)
    fight.drain([CloseTurn()])
    fight.consequences()
    assert seen(fight, mark) == [
        ("turn_closing", "a"),
        ("turn_ended", "a"),
        ("resource_changed", "b"),
        ("turn_started", "b"),
        ("turn_skipped", "b"),
        ("status_removed", "b"),
        ("turn_closing", "b"),
        ("turn_ended", "b"),
        ("resource_changed", "a"),
        ("turn_started", "a"),
    ]
    assert (
        fight.state.timeline.readiness == {"a": 0, "b": 600}
        and fight.state.turn.number == 3
    )


def test_a_unit_down_in_its_own_turn_only_ends_it():
    fight = duel(unit("c", at=(4, 4), stats={"speed": 10}))
    fight.start()
    mark = len(fight.state.log)
    knock_out(fight, "a")
    assert seen(fight, mark)[:3] == [
        ("knocked_out", "a"),
        ("turn_ended", "a"),
        ("resource_changed", "b"),
    ]
    assert fight.state.turn.unit == "b" and "a" not in fight.state.timeline.readiness


def test_objectives_end_the_battle_and_its_reactions_still_run():
    fight = duel(
        objectives=[WIN],
        direction=[reaction("battle_ended", to(None, say("victory!")))],
    )
    fight.start()
    knock_out(fight, "b")
    assert fight.state.outcome == Outcome(
        Result.VICTORY, "objective", turns=1, objectives=("win",)
    )
    assert (
        seen(fight)[-2:] == [("battle_ended", None), ("dialogue", None)]
        and fight.state.turn.unit == "a"
    )


def test_objectives_with_different_results_draw():
    fight = duel(objectives=[WIN, LOSE])
    fight.start()
    knock_out(fight, "a", "b")
    assert fight.state.outcome == Outcome(
        Result.DRAW, "objective", turns=1, objectives=("win", "lose")
    )


def test_default_objectives_look_at_bosses():
    fight = duel(unit("boss", team="opponent", at=(4, 4), boss=True))
    fight.start()
    knock_out(fight, "boss")
    assert fight.state.outcome == Outcome(
        Result.VICTORY, "objective", turns=1, objectives=("opponents_out",)
    )


def test_turn_limit_and_frozen_timeline():
    fight = duel(turn_limit=1)
    fight.start()
    fight.drain([CloseTurn()])
    fight.consequences()
    assert fight.state.outcome == Outcome(Result.DRAW, "turn_limit", turns=1)
    frozen = duel(a_speed=0, b_speed=0)
    frozen.start()
    assert frozen.state.outcome == Outcome(Result.DRAW, "no_one_can_act", turns=0)


def started_at_the_limit(limit=1, **fields):
    fight = duel(turn_limit=limit, **fields)
    fight.start()
    return fight


def test_a_turn_that_waits_for_a_command_changes_nothing():
    fight = duel()
    fight.start()
    before, turn = len(fight.state.log), fight.state.turn
    fight.consequences()
    assert len(fight.state.log) == before and fight.state.turn is turn


def test_a_battle_that_has_an_outcome_starts_no_turn():
    fight = duel()
    fight.state.outcome = Outcome(Result.DRAW, "turn_limit", turns=0)
    fight.consequences()
    assert fight.state.log == [] and fight.state.turn is None
    assert fight.state.outcome == Outcome(Result.DRAW, "turn_limit", turns=0)


def test_turns_follow_each_other_by_themselves_until_the_turn_limit():
    fight = duel(turn_limit=4)
    stunned(fight, "a")
    stunned(fight, "b")
    fight.start()
    starts = [e.subject for e in fight.state.log if e.kind == EventKind.TURN_STARTED]
    assert starts == ["a", "b", "a", "b"]
    assert fight.state.outcome == Outcome(Result.DRAW, "turn_limit", turns=4)
    assert (
        fight.state.log[-1].kind == EventKind.BATTLE_ENDED and fight.state.turn is None
    )


def test_the_turn_limit_also_stops_the_extra_turns():
    fight = started_at_the_limit()
    fight.state.timeline.extra.append("b")
    close(fight)
    assert fight.state.outcome == Outcome(Result.DRAW, "turn_limit", turns=1)
    assert fight.state.timeline.extra == ["b"]


def test_a_charge_that_is_ready_resolves_even_at_the_turn_limit():
    fight = started_at_the_limit()
    fight.state.timeline.charges.append(
        ChargeEntry(1, "b", "slash", (0, 0), None, 100, 1000)
    )
    close(fight)
    [used] = [e for e in fight.state.log if e.kind == EventKind.SKILL_USED]
    assert (used.cause, used.data["recipients"], used.data["from_charge"]) == (
        "b",
        ["a"],
        True,
    )
    assert fight.state.timeline.charges == []
    assert fight.state.outcome == Outcome(Result.DRAW, "turn_limit", turns=1)


def test_a_charge_that_comes_after_the_turn_that_ends_the_battle_does_not_resolve():
    fight = started_at_the_limit()
    fight.state.timeline.charges.append(
        ChargeEntry(1, "b", "slash", (0, 0), None, 1, 0)
    )
    close(fight)
    assert not [e for e in fight.state.log if e.kind == EventKind.SKILL_USED]
    assert [c.number for c in fight.state.timeline.charges] == [1]
    assert fight.state.outcome == Outcome(Result.DRAW, "turn_limit", turns=1)


def test_extra_turns_come_first_in_order_and_one_that_no_longer_fights_is_lost():
    fight = duel(
        unit("c", at=(4, 4), stats={"speed": 10}),
        unit("d", team="opponent", at=(4, 3), stats={"speed": 5}),
    )
    fight.start()
    knock_out(fight, "b")
    timeline = fight.state.timeline
    timeline.extra += ["b", "c", "a", "c"]
    readiness, mark = dict(timeline.readiness), len(fight.state.log)

    def playing():
        return fight.state.turn.unit, fight.state.turn.extra, list(timeline.extra)

    close(fight)
    assert seen(fight, mark) == [
        ("turn_closing", "a"),
        ("turn_ended", "a"),
        ("resource_changed", "c"),
        ("turn_started", "c"),
    ]
    assert playing() == ("c", True, ["a", "c"]) and timeline.readiness == readiness
    close(fight)
    assert playing() == ("a", True, ["c"]) and timeline.readiness == readiness
    close(fight)
    assert playing() == ("c", True, []) and timeline.readiness == readiness
    close(fight)
    assert playing() == ("a", False, [])
    assert timeline.readiness == {"a": 0, "c": 200, "d": 100}
    started = [e.data for e in fight.state.log if e.kind == EventKind.TURN_STARTED]
    assert [(t["battle_turns"], t["unit_turns"], t["extra"]) for t in started[1:]] == [
        (2, 1, True),
        (3, 2, True),
        (4, 2, True),
        (5, 3, False),
    ]


def test_time_passes_for_every_entry_at_its_own_speed():
    fight = duel()
    fight.start()
    fight.state.timeline.charges.append(
        ChargeEntry(1, "b", "slash", None, "a", 50, 100)
    )
    close(fight)
    assert (fight.state.turn.unit, fight.state.turn.number) == ("b", 2)
    assert fight.state.timeline.readiness == {"a": 300, "b": 40}
    assert fight.state.timeline.charges[0].readiness == 250


def test_the_effects_of_the_following_turns_count_toward_the_cap_of_the_command():
    fight = duel()
    fight.start()
    fight.begin_chain()
    fight.drain([Emit([]) for _ in range(EFFECT_CAP - 3)] + [CloseTurn()])
    fight.consequences()
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "effect_cap", turns=1)


def test_the_cap_cannot_swallow_the_end_of_the_battle():
    fight = duel()
    fight.start()
    fight.begin_chain()
    fight.state.units["b"].hp = 0
    fight.drain([Emit([]) for _ in range(EFFECT_CAP - 1)] + [KnockOut("b", None)])
    fight.consequences()
    assert fight.state.outcome == Outcome(
        Result.VICTORY, "objective", turns=1, objectives=("opponents_out",)
    )
    assert fight.state.log[-1].kind == EventKind.BATTLE_ENDED


def test_starting_a_battle_begins_a_new_chain():
    fight = duel()
    fight.drain([Emit([]) for _ in range(EFFECT_CAP)])
    fight.start()
    assert fight.state.outcome is None and fight.state.turn.unit == "a"


def test_the_battle_is_a_draw_when_the_units_are_stopped_after_some_turns():
    fight = duel()
    fight.start()
    for unit_id in ("a", "b"):
        fight.state.units[unit_id].statuses.append(
            StatusInstance("stop", None, None, None, 60, 0)
        )
    close(fight)
    assert fight.state.outcome == Outcome(Result.DRAW, "no_one_can_act", turns=1)
