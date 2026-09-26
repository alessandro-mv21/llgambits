from copy import deepcopy

import pytest

from src.sim.battle import execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import (
    EndTurnCommand,
    IllegalCommandError,
    UseSkillCommand,
)
from src.sim.damage import DamageResult, DamageStep
from src.sim.events import DamagedEvent, KOEvent
from src.sim.state import BattleOutcome, BattleState
from src.sim.targeting import reachable_destinations
from src.sim.testing import ATTACK, create_test_unit
from src.sim.timeline import preview_turns
from src.sim.unit import Team


@pytest.fixture
def state() -> BattleState:
    # "a" is the fastest, so it acts first; "b" is in range and dies in one hit
    state = new_battle_state(
        Board(5, 5),
        [
            create_test_unit(
                BoardPosition(0, 0),
                unit_id="a",
                team=Team.PLAYER,
                speed=110,
                skill_ids=("attack",),
            ),
            create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
            create_test_unit(
                BoardPosition(4, 4), unit_id="c", team=Team.OPPONENT, speed=90
            ),
        ],
        [ATTACK],
    )
    state.unit("b").current_hp = 1
    return state


def test_lethal_hit_knocks_out_and_leaves_the_body(state: BattleState) -> None:
    events = execute_command(
        state, UseSkillCommand(actor_id="a", skill_id="attack", target_id="b")
    )

    assert events == [
        DamagedEvent(
            source_id="a",
            target_id="b",
            damage=1,
            remaining_hp=0,
            result=DamageResult(steps=(DamageStep(label="base", total=2),)),
        ),
        KOEvent(unit_id="b"),
    ]

    b = state.unit("b")
    assert not b.is_alive
    assert "b" not in state.next_turn_time
    assert b.position == BoardPosition(1, 0)


def test_non_lethal_hit_keeps_unit_in_timeline(state: BattleState) -> None:
    state.unit("b").current_hp = 10

    execute_command(
        state, UseSkillCommand(actor_id="a", skill_id="attack", target_id="b")
    )

    assert state.unit("b").is_alive
    assert "b" in state.next_turn_time


def test_knocked_out_unit_is_not_a_target(state: BattleState) -> None:
    state.unit("b").current_hp = 0
    before = deepcopy(state)

    assert "b" not in UseSkillCommand.targets_in_range(state, "a", "attack")
    with pytest.raises(IllegalCommandError):
        execute_command(
            state, UseSkillCommand(actor_id="a", skill_id="attack", target_id="b")
        )
    assert state == before


def test_body_blocks_movement(state: BattleState) -> None:
    execute_command(
        state, UseSkillCommand(actor_id="a", skill_id="attack", target_id="b")
    )

    assert BoardPosition(1, 0) not in reachable_destinations(state, "a")


def test_knocked_out_unit_no_longer_takes_turns(state: BattleState) -> None:
    execute_command(
        state, UseSkillCommand(actor_id="a", skill_id="attack", target_id="b")
    )
    n = 10

    preview = preview_turns(state, n)
    played = []
    for _ in range(n):
        unit_id = state.turn_state.unit_id
        played.append(unit_id)
        execute_command(state, EndTurnCommand(actor_id=unit_id))

    assert "b" not in preview
    assert played == preview


def test_battle_goes_on_while_one_unit_stands(state: BattleState) -> None:
    assert state.outcome is None

    execute_command(
        state, UseSkillCommand(actor_id="a", skill_id="attack", target_id="b")
    )

    assert state.outcome is None  # "c" is still alive


def test_team_with_every_unit_knocked_out_loses(state: BattleState) -> None:
    state.unit("c").current_hp = 0

    execute_command(
        state, UseSkillCommand(actor_id="a", skill_id="attack", target_id="b")
    )

    assert state.outcome == BattleOutcome(winner=Team.PLAYER)
