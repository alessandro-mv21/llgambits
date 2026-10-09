import pytest

from src.sim.battle import execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import (
    EndTurnCommand,
    IllegalCommandError,
    MoveCommand,
)
from src.sim.skills import DamageDef, Relation, SkillDef, UnitsInArea
from src.sim.state import BattleState
from src.sim.targeting import reachable_destinations
from src.sim.testing import create_test_unit, effects_on, use_skill
from src.sim.unit import Team

SHOT = SkillDef(
    id="shot",
    name="Shot",
    max_distance=2,
    effects=effects_on(UnitsInArea(side=Relation.ENEMY), DamageDef(power=2)),
)
"""A ranged skill that reaches two cells away."""

FAR_CORNER = BoardPosition(4, 3)
"""Default cell of the enemy, away from every obstacle of the tests."""


def battle(
    obstacles: set[BoardPosition],
    mover: BoardPosition,
    enemy: BoardPosition = FAR_CORNER,
    movement_range: int = 2,
) -> BattleState:
    """A 5 x 4 battle where "mover" plays first against a single enemy."""
    return new_battle_state(
        Board(width=5, height=4, obstacles=frozenset(obstacles)),
        [
            create_test_unit(
                mover,
                "mover",
                movement_range=movement_range,
                speed=110,
                skill_ids=("shot",),
            ),
            create_test_unit(enemy, "enemy", team=Team.OPPONENT),
        ],
        [SHOT],
    )


def test_obstacles_reshape_the_reachable_cells() -> None:
    state = battle({BoardPosition(1, 1)}, mover=BoardPosition(0, 1))

    assert reachable_destinations(state, "mover") == {
        BoardPosition(0, 0): 1,
        BoardPosition(0, 2): 1,
        BoardPosition(1, 0): 2,
        BoardPosition(1, 2): 2,
        BoardPosition(0, 3): 2,
    }


def test_cell_behind_an_obstacle_is_out_of_reach() -> None:
    state = battle({BoardPosition(1, 1)}, mover=BoardPosition(0, 1))
    straight = MoveCommand(
        actor_id="mover", path=(BoardPosition(1, 1), BoardPosition(2, 1))
    )

    # the way around is too long, the straight way is blocked
    with pytest.raises(IllegalCommandError, match="costs 4 movement"):
        execute_command(state, MoveCommand.to(state, "mover", BoardPosition(2, 1)))
    with pytest.raises(IllegalCommandError, match="crosses an obstacle at"):
        execute_command(state, straight)


def test_cannot_move_onto_an_obstacle() -> None:
    state = battle({BoardPosition(1, 0)}, mover=BoardPosition(0, 0))

    with pytest.raises(IllegalCommandError, match="Destination is an obstacle"):
        execute_command(state, MoveCommand.to(state, "mover", BoardPosition(1, 0)))


def test_obstacles_do_not_block_skills() -> None:
    state = battle(
        {BoardPosition(1, 0)}, mover=BoardPosition(0, 0), enemy=BoardPosition(2, 0)
    )

    execute_command(state, use_skill(state, "mover", "shot", "enemy"))

    assert state.unit("enemy").current_hp == 8


def test_walled_in_unit_can_only_end_its_turn() -> None:
    state = battle(
        {BoardPosition(1, 0), BoardPosition(0, 1)}, mover=BoardPosition(0, 0)
    )

    assert reachable_destinations(state, "mover") == {}
    execute_command(state, EndTurnCommand(actor_id="mover"))
    assert state.turn_state.unit_id == "enemy"


@pytest.mark.parametrize(
    "obstacle", [BoardPosition(-1, 0), BoardPosition(5, 0), BoardPosition(0, 4)]
)
def test_board_rejects_obstacles_outside_it(obstacle: BoardPosition) -> None:
    with pytest.raises(ValueError, match="outside the board"):
        Board(width=5, height=4, obstacles=frozenset({obstacle}))
