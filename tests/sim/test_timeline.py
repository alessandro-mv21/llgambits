from src.sim.actions import EndTurnAction
from src.sim.battle import execute_action, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.timeline import preview_turns
from src.sim.utils.debug_tools import create_test_unit


def test_preview_matches_real_turns() -> None:
    state = new_battle_state(
        Board(5, 5),
        [
            create_test_unit(BoardPosition(0, 0), unit_id="a", speed=95),
            create_test_unit(BoardPosition(1, 0), unit_id="b", speed=100),
            create_test_unit(BoardPosition(2, 0), unit_id="c", speed=110),
        ],
    )
    n = 30  # long enough for the faster units to gain extra turns

    preview = preview_turns(state, n)

    played = []
    for _ in range(n):
        unit_id = state.turn_state.unit_id
        played.append(unit_id)
        execute_action(state, EndTurnAction(actor_id=unit_id))

    assert played == preview
