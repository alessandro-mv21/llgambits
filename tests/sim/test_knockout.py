from copy import deepcopy

import pytest

from src.sim.actions import (
    AttackAction,
    EndTurnAction,
    IllegalActionError,
)
from src.sim.battle import execute_action, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.damage import DamageResult, DamageStep
from src.sim.events import DamagedEvent, KOEvent
from src.sim.state import BattleState
from src.sim.targeting import legal_destinations
from src.sim.testing import create_test_unit
from src.sim.timeline import preview_turns


@pytest.fixture
def state() -> BattleState:
    # "a" is the fastest, so it acts first; "b" is in range and dies in one hit
    state = new_battle_state(
        Board(5, 5),
        [
            create_test_unit(BoardPosition(0, 0), unit_id="a", team="A", speed=110),
            create_test_unit(BoardPosition(1, 0), unit_id="b", team="B"),
            create_test_unit(BoardPosition(4, 4), unit_id="c", team="B", speed=90),
        ],
    )
    state.get_unit_from_id("b").current_hp = 1
    return state


def test_lethal_hit_knocks_out_and_leaves_the_body(state: BattleState) -> None:
    events = execute_action(state, AttackAction(actor_id="a", target_id="b"))

    assert events == [
        DamagedEvent(
            unit_id="a",
            target_id="b",
            damage=1,
            remaining_hp=0,
            result=DamageResult(steps=(DamageStep(label="base", total=2),)),
        ),
        KOEvent(unit_id="b"),
    ]

    b = state.get_unit_from_id("b")
    assert not b.is_alive
    assert "b" not in state.next_action_time
    assert b.position == BoardPosition(1, 0)


def test_non_lethal_hit_keeps_unit_in_timeline(state: BattleState) -> None:
    state.get_unit_from_id("b").current_hp = 10

    execute_action(state, AttackAction(actor_id="a", target_id="b"))

    assert state.get_unit_from_id("b").is_alive
    assert "b" in state.next_action_time


def test_knocked_out_unit_is_not_a_target(state: BattleState) -> None:
    state.get_unit_from_id("b").current_hp = 0
    before = deepcopy(state)

    assert "b" not in AttackAction.legal_targets(state, "a")
    with pytest.raises(IllegalActionError):
        execute_action(state, AttackAction(actor_id="a", target_id="b"))
    assert state == before


def test_body_blocks_movement(state: BattleState) -> None:
    execute_action(state, AttackAction(actor_id="a", target_id="b"))

    assert BoardPosition(1, 0) not in legal_destinations(state, "a")


def test_knocked_out_unit_no_longer_takes_turns(state: BattleState) -> None:
    execute_action(state, AttackAction(actor_id="a", target_id="b"))
    n = 10

    preview = preview_turns(state, n)
    played = []
    for _ in range(n):
        unit_id = state.turn_state.unit_id
        played.append(unit_id)
        execute_action(state, EndTurnAction(actor_id=unit_id))

    assert "b" not in preview
    assert played == preview


def test_no_team_is_defeated_while_one_unit_stands(state: BattleState) -> None:
    assert state.defeated_team() is None

    execute_action(state, AttackAction(actor_id="a", target_id="b"))

    assert state.defeated_team() is None  # "c" is still alive


def test_team_with_every_unit_knocked_out_is_defeated(state: BattleState) -> None:
    state.get_unit_from_id("c").current_hp = 0

    execute_action(state, AttackAction(actor_id="a", target_id="b"))

    assert state.defeated_team() == "B"
