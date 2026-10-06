from copy import deepcopy
from itertools import pairwise

import pytest

from src.sim.battle import apply_effects, execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import IllegalCommandError, MoveCommand
from src.sim.effects import KOEffect, MoveEffect
from src.sim.events import MovedEvent
from src.sim.state import BattleState
from src.sim.targeting import shortest_path
from src.sim.testing import create_test_unit
from src.sim.unit import Team


def cells(*coordinates: tuple[int, int]) -> tuple[BoardPosition, ...]:
    return tuple(BoardPosition(x, y) for x, y in coordinates)


@pytest.fixture
def state() -> BattleState:
    # "a" (range 3) acts first from (0, 0); an obstacle at (1, 1),
    # "b" on (3, 0) and "c" on (0, 3)
    return new_battle_state(
        Board(5, 5, obstacles=frozenset({BoardPosition(1, 1)})),
        [
            create_test_unit(
                BoardPosition(0, 0), unit_id="a", speed=110, movement_range=3
            ),
            create_test_unit(BoardPosition(3, 0), unit_id="b", team=Team.OPPONENT),
            create_test_unit(BoardPosition(0, 3), unit_id="c"),
        ],
    )


def move(*coordinates: tuple[int, int]) -> MoveCommand:
    return MoveCommand(actor_id="a", path=cells(*coordinates))


def test_move_emits_one_event_per_step(state: BattleState) -> None:
    events = execute_command(state, move((1, 0), (2, 0), (2, 1)))

    steps = cells((0, 0), (1, 0), (2, 0), (2, 1))
    assert events == [
        MovedEvent(unit_id="a", origin=origin, destination=destination)
        for origin, destination in pairwise(steps)
    ]
    assert state.unit("a").position == BoardPosition(2, 1)
    assert state.turn_state.has_moved


def test_a_longer_path_within_range_is_legal(state: BattleState) -> None:
    execute_command(state, move((0, 1), (0, 2), (1, 2)))

    assert state.unit("a").position == BoardPosition(1, 2)


def test_move_to_follows_the_shortest_path(state: BattleState) -> None:
    command = MoveCommand.to(state, "a", BoardPosition(2, 1))

    assert command.path == shortest_path(state, "a", BoardPosition(2, 1))
    assert command.path == cells((1, 0), (2, 0), (2, 1))
    assert command.destination == BoardPosition(2, 1)


def test_move_to_an_unreachable_cell_reports_why(state: BattleState) -> None:
    command = MoveCommand.to(state, "a", BoardPosition(1, 1))

    with pytest.raises(IllegalCommandError, match="Destination is an obstacle"):
        execute_command(state, command)


@pytest.mark.parametrize(
    ("command", "message"),
    [
        (move(), "path is empty"),
        (move((2, 0)), r"\(2, 0\) is not next to \(0, 0\)"),
        (move((1, 0), (0, 0), (0, 1)), r"enters \(0, 0\) twice"),
        (move((0, -1), (1, -1), (1, 0)), r"leaves the board at \(0, -1\)"),
        (move((0, 1), (1, 1), (2, 1)), r"crosses an obstacle at \(1, 1\)"),
        (move((1, 0), (2, 0), (3, 0), (4, 0)), r"crosses a unit at \(3, 0\)"),
        (move((1, 0), (2, 0), (2, 1), (2, 2)), "4 steps long, but a can move 3"),
    ],
)
def test_illegal_paths_are_rejected_without_changes(
    state: BattleState, command: MoveCommand, message: str
) -> None:
    before = deepcopy(state)

    with pytest.raises(IllegalCommandError, match=message):
        execute_command(state, command)

    assert state == before


def test_knocked_out_unit_does_not_move(state: BattleState) -> None:
    state.unit("c").current_hp = 0
    apply_effects(state, [KOEffect(unit_id="c")])

    events = apply_effects(
        state, [MoveEffect(unit_id="c", destination=BoardPosition(0, 4))]
    )

    assert events == []
    assert state.unit("c").position == BoardPosition(0, 3)
