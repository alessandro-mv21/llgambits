from copy import deepcopy

from src.sim.battle import new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.damage import DamageHit, DamageStep, compute_damage
from src.sim.testing import create_test_unit
from src.sim.unit import Team


def test_compute_damage_starts_from_base_and_does_not_change_state() -> None:
    state = new_battle_state(
        Board(3, 3),
        [
            create_test_unit(BoardPosition(0, 0), unit_id="a", team=Team.PLAYER),
            create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
        ],
    )
    before = deepcopy(state)

    result = compute_damage(state, DamageHit(source_id="a", target_id="b", base=3))

    assert result.steps == (DamageStep(label="base", total=3),)
    assert result.final == 3
    assert state == before
