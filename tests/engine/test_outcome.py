import pytest

from src.engine.defs.base import Result, UnitStatus
from src.engine.effects.turn import CloseTurn
from src.engine.events import EventKind
from src.engine.outcome import check_outcome
from tests.engine.helpers import (
    knock_out,
    make_battle,
    make_catalog,
    make_state,
    reaction,
    say,
    scenario,
    seen,
    to,
    unit,
)

KO, EXITED, RESERVE = UnitStatus.KO, UnitStatus.EXITED, UnitStatus.RESERVE


def ko_of(id, unit_id, result):
    return {
        "id": id,
        "result": result,
        "text": f"{unit_id} down",
        "condition": {"unit_state": "ko", "of": unit_id},
    }


def state_with(objectives, *down, **inactive):
    """A state where a, b and c are on the field except those in `down`, KO."""
    units = [unit("a"), unit("b", team="opponent", at=(2, 0)), unit("c", at=(1, 1))]
    state = make_state(make_catalog(scenario=scenario(*units, objectives=objectives)))
    state.battle_turns = 3
    for unit_id in down:
        state.units[unit_id].unit_state = KO
    state.objectives.update(inactive)
    return state


def test_no_objective_that_holds_gives_no_outcome():
    state = state_with(
        [ko_of("win", "b", "victory"), ko_of("lose", "a", "defeat")], "c"
    )
    assert check_outcome(state) is None


def test_the_objectives_that_hold_give_their_result_and_the_turns_so_far():
    state = state_with(
        [ko_of("win", "b", "victory"), ko_of("lose", "a", "defeat")], "b"
    )
    outcome = check_outcome(state)
    assert (outcome.result, outcome.reason, outcome.turns) == (
        Result.VICTORY,
        "objective",
        3,
    )
    assert outcome.objectives == ("win",)


def test_an_objective_that_is_not_active_does_not_count():
    state = state_with([ko_of("win", "b", "victory")], "b", win=False)
    assert check_outcome(state) is None


def test_objectives_with_the_same_result_agree_and_are_listed_as_the_scenario_writes_them():
    objectives = [ko_of("second", "c", "victory"), ko_of("first", "b", "victory")]
    outcome = check_outcome(state_with(objectives, "b", "c"))
    assert (outcome.result, outcome.objectives) == (Result.VICTORY, ("second", "first"))


@pytest.mark.parametrize(
    "results",
    [("victory", "defeat"), ("victory", "draw"), ("defeat", "draw"), ("draw", "draw")],
)
def test_objectives_with_different_results_make_a_draw_and_two_draws_are_one(results):
    objectives = [ko_of("one", "b", results[0]), ko_of("two", "c", results[1])]
    outcome = check_outcome(state_with(objectives, "b", "c"))
    assert (outcome.result, outcome.objectives) == (Result.DRAW, ("one", "two"))


def test_the_objectives_of_the_scenario_replace_the_default_ones():
    state = state_with([ko_of("lose", "a", "defeat")], "b")
    assert check_outcome(state) is None


def teams(*members):
    """A state with units made of (id, team, boss) in this order."""
    units = [
        unit(id, team=team, at=(x, 0), boss=boss)
        for x, (id, team, boss) in enumerate(members)
    ]
    state = make_state(make_catalog(scenario=scenario(*units)))
    state.battle_turns = 2
    return state


PLAYER, OPPONENT = "player", "opponent"
DEFAULTS = [
    # No bosses: a team is out when none of its units is on the field.
    (
        [("a", PLAYER, False), ("b", OPPONENT, False), ("c", OPPONENT, False)],
        {"b": KO},
        None,
    ),
    (
        [("a", PLAYER, False), ("b", OPPONENT, False), ("c", OPPONENT, False)],
        {"b": KO, "c": EXITED},
        "opponents_out",
    ),
    ([("a", PLAYER, False), ("b", OPPONENT, False)], {"b": RESERVE}, "opponents_out"),
    (
        [("a", PLAYER, False), ("b", PLAYER, False), ("c", OPPONENT, False)],
        {"a": KO},
        None,
    ),
    (
        [("a", PLAYER, False), ("b", PLAYER, False), ("c", OPPONENT, False)],
        {"a": KO, "b": KO},
        "players_out",
    ),
    # With bosses only they count: the others may fall or stay.
    (
        [("a", PLAYER, False), ("b", OPPONENT, True), ("c", OPPONENT, False)],
        {"c": KO},
        None,
    ),
    (
        [("a", PLAYER, False), ("b", OPPONENT, True), ("c", OPPONENT, False)],
        {"b": KO},
        "opponents_out",
    ),
    (
        [("a", PLAYER, False), ("b", OPPONENT, True), ("c", OPPONENT, False)],
        {"b": EXITED},
        "opponents_out",
    ),
    (
        [("a", PLAYER, False), ("b", OPPONENT, True), ("c", OPPONENT, False)],
        {"b": RESERVE},
        "opponents_out",
    ),
    (
        [("a", PLAYER, False), ("b", OPPONENT, True), ("c", OPPONENT, True)],
        {"b": KO},
        None,
    ),
    (
        [("a", PLAYER, False), ("b", OPPONENT, True), ("c", OPPONENT, True)],
        {"b": KO, "c": EXITED},
        "opponents_out",
    ),
    (
        [("a", PLAYER, True), ("b", PLAYER, False), ("c", OPPONENT, False)],
        {"b": KO},
        None,
    ),
    (
        [("a", PLAYER, True), ("b", PLAYER, False), ("c", OPPONENT, False)],
        {"a": KO},
        "players_out",
    ),
]


@pytest.mark.parametrize(("members", "down", "out"), DEFAULTS)
def test_a_team_is_out_without_its_bosses_on_the_field_or_without_units_if_it_has_none(
    members, down, out
):
    state = teams(*members)
    for unit_id, unit_state in down.items():
        state.units[unit_id].unit_state = unit_state
    outcome = check_outcome(state)
    if out is None:
        assert outcome is None
    else:
        result = Result.VICTORY if out == "opponents_out" else Result.DEFEAT
        assert (outcome.result, outcome.reason, outcome.turns) == (
            result,
            "objective",
            2,
        )
        assert outcome.objectives == (out,)


def test_both_teams_out_at_once_is_a_draw_with_both_default_objectives():
    state = teams(("a", PLAYER, False), ("b", OPPONENT, False))
    state.units["a"].unit_state = state.units["b"].unit_state = KO
    outcome = check_outcome(state)
    assert (outcome.result, outcome.objectives) == (
        Result.DRAW,
        ("opponents_out", "players_out"),
    )


def duel(**fields):
    return make_battle(
        make_catalog(
            scenario=scenario(
                unit("a"), unit("b", team="opponent", at=(2, 0)), **fields
            )
        )
    )


def test_the_end_of_the_battle_announces_the_outcome_to_the_log():
    fight = duel(objectives=[ko_of("win", "b", "victory")])
    fight.start()
    knock_out(fight, "b")
    ended = fight.state.log[-1]
    assert ended.kind == EventKind.BATTLE_ENDED
    assert dict(ended.data) == {
        "result": Result.VICTORY,
        "reason": "objective",
        "objectives": ["win"],
    }
    assert ended == fight.state.outcome.to_event()


def test_a_battle_that_has_ended_goes_no_further():
    fight = duel(
        objectives=[ko_of("win", "b", "victory")],
        direction=[reaction("battle_ended", to(None, say("done")))],
    )
    fight.start()
    knock_out(fight, "b")
    outcome, size = fight.state.outcome, len(fight.state.log)
    fight.consequences()
    fight.drain([CloseTurn()])
    fight.consequences()
    assert fight.state.outcome == outcome
    assert [kind for kind, _ in seen(fight, size)] == ["turn_closing", "turn_ended"]


def test_the_objectives_are_checked_after_the_start_of_a_turn():
    survive = {
        "id": "survive",
        "result": "victory",
        "text": "Last two turns",
        "condition": {"compare": {"quantity": "turns"}, "op": ">=", "value": 2},
    }
    fight = duel(objectives=[survive])
    fight.start()
    assert fight.state.outcome is None
    fight.drain([CloseTurn()])
    fight.consequences()
    assert [kind for kind, _ in seen(fight)][-2:] == ["turn_started", "battle_ended"]
    assert fight.state.outcome.turns == 2 and fight.state.turn.unit == "b"
