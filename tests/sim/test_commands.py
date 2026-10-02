from copy import deepcopy

import pytest

from src.sim.battle import execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import EndTurnCommand, IllegalCommandError, MoveCommand
from src.sim.state import BattleState
from src.sim.unit import BattleUnit, Team, UnitStats


@pytest.fixture
def state() -> BattleState:
    return new_battle_state(
        Board(width=5, height=5),
        [
            BattleUnit(
                id="pippo",
                position=BoardPosition(0, 0),
                team=Team.PLAYER,
                base_stats=UnitStats(
                    max_hp=10, movement_range=2, attack=5, defence=0, speed=110
                ),
                current_hp=10,
                current_ap=10,
            ),
            BattleUnit(
                id="paperino",
                position=BoardPosition(4, 4),
                team=Team.OPPONENT,
                base_stats=UnitStats(
                    max_hp=10, movement_range=2, attack=5, defence=0, speed=100
                ),
                current_hp=10,
                current_ap=10,
            ),
        ],
    )


def test_legal_move_changes_position_and_consumes_movement(state: BattleState) -> None:
    command = MoveCommand(actor_id="pippo", target_position=BoardPosition(2, 0))

    execute_command(state, command)

    assert state.unit("pippo").position == BoardPosition(2, 0)
    assert state.turn_state.has_moved


def test_illegal_move_does_not_change_state(state: BattleState) -> None:
    command = MoveCommand(actor_id="pippo", target_position=BoardPosition(3, 0))
    before = deepcopy(state)

    with pytest.raises(IllegalCommandError):
        execute_command(state, command)

    assert state == before


def test_cannot_move_twice_in_a_turn(state: BattleState) -> None:
    execute_command(
        state, MoveCommand(actor_id="pippo", target_position=BoardPosition(1, 0))
    )

    with pytest.raises(IllegalCommandError):
        execute_command(
            state, MoveCommand(actor_id="pippo", target_position=BoardPosition(2, 0))
        )


def test_cannot_act_out_of_turn(state: BattleState) -> None:
    command = MoveCommand(actor_id="paperino", target_position=BoardPosition(3, 4))

    with pytest.raises(IllegalCommandError):
        execute_command(state, command)


def test_end_turn_selects_next_unit_and_resets_movement(state: BattleState) -> None:
    execute_command(
        state, MoveCommand(actor_id="pippo", target_position=BoardPosition(1, 0))
    )

    execute_command(state, EndTurnCommand(actor_id="pippo"))

    assert state.turn_state.unit_id == "paperino"
    assert not state.turn_state.has_moved
