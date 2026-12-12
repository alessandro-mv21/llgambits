from itertools import pairwise

import pytest

from src.engine.defs.base import Direction, Facing
from src.engine.defs.scenario import BoardDef
from src.engine.space import (
    Grid,
    Route,
    ball,
    cheapest_paths,
    cross,
    facing_toward,
    facing_toward_nearest,
    hit_direction,
    path_problem,
    step_facing,
)

TOWER = Grid(5, 3, frozenset(), ((0, 1, 2, 5, 5), (0, 1, 2, 4, 4), (0, 0, 0, 0, 0)))
FLAT = Grid(5, 5, frozenset(), ((0,) * 5,) * 5)
HILL = Grid(5, 3, frozenset({(0, 2)}), TOWER.elevation)


def one(cell):
    return 1


def mud(cell):
    return 3 if cell == (1, 1) else 1


def test_the_archer_tower():
    routes = cheapest_paths(TOWER, (0, 0), max_cost=4, jump=2, blocked=(), cost=one)
    assert routes[(3, 1)] == Route(4, ((0, 1), (1, 1), (2, 1), (3, 1)))
    low = cheapest_paths(TOWER, (0, 0), max_cost=99, jump=1, blocked=(), cost=one)
    assert not {(3, 0), (3, 1), (4, 0), (4, 1)} & low.keys()


def test_ties_follow_the_fixed_order():
    # Start (1, 1): an obstacle on its right and an occupied cell below it.
    # The cells at cost 1 are discovered up, then left; (0, 0) is first reached
    # through (1, 0) at cost 2, and the later path through (0, 1) costs the same,
    # so it does not replace it. (3, 0) costs 3, beyond max_cost.
    grid = Grid(4, 3, frozenset({(2, 1)}), ((0,) * 4,) * 3)
    routes = cheapest_paths(
        grid, (1, 1), max_cost=2, jump=2, blocked={(1, 2)}, cost=one
    )
    assert list(routes) == [(1, 0), (0, 1), (0, 0), (2, 0), (0, 2)]
    assert routes[(0, 0)] == Route(2, ((1, 0), (0, 0)))
    assert not {(2, 1), (1, 2), (2, 2), (3, 0)} & routes.keys()


@pytest.mark.parametrize(
    ("path", "problem"),
    [
        ([(0, 1), (2, 1)], "step 2: (2, 1) is not next to (0, 1)"),
        ([(0, -1)], "step 1: (0, -1) is outside the board"),
        ([(0, 1), (0, 2)], "step 2: (0, 2) is an obstacle"),
        ([(1, 0)], "step 1: (1, 0) is occupied"),
        (
            [(0, 1), (1, 1), (2, 1), (2, 0), (3, 0)],
            "step 5: the climb to (3, 0) is 3, jump is 2",
        ),
        ([(0, 1), (0, 0)], "step 2: (0, 0) is visited twice"),
        ([(0, 1), (1, 1), (2, 1), (3, 1)], "the path costs 6, movement is 4"),
        ([(0, 1), (1, 1)], None),
    ],
)
def test_path_problems(path, problem):
    assert (
        path_problem(HILL, (0, 0), path, movement=4, jump=2, blocked={(1, 0)}, cost=mud)
        == problem
    )


def test_areas_are_ordered_and_clipped():
    assert ball(TOWER, (2, 1), 1) == [(2, 1), (2, 0), (1, 1), (3, 1), (2, 2)]
    assert ball(TOWER, (0, 0), 1) == [(0, 0), (1, 0), (0, 1)]
    assert cross(FLAT, (2, 2), 2) == [
        (2, 1),
        (1, 2),
        (3, 2),
        (2, 3),
        (2, 0),
        (0, 2),
        (4, 2),
        (2, 4),
    ]


def test_the_grid_is_built_from_a_board():
    flat = Grid.from_board(BoardDef(width=3, height=2, obstacles=[(1, 1)]))
    assert flat == Grid(3, 2, frozenset({(1, 1)}), ((0, 0, 0), (0, 0, 0)))
    raised = Grid.from_board(BoardDef(width=2, height=2, elevation=[[0, 3], [1, 2]]))
    assert raised.height_at((1, 0)) == 3
    assert raised.height_at((0, 1)) == 1


def test_neighbors_are_inside_and_ordered():
    assert FLAT.neighbors((2, 2)) == [(2, 1), (2, 3), (1, 2), (3, 2)]
    assert FLAT.neighbors((0, 0)) == [(0, 1), (1, 0)]
    assert FLAT.inside((4, 4))
    assert not FLAT.inside((5, 0))
    assert not FLAT.inside((0, -1))


def test_facing():
    steps = [(3, 4), (3, 3), (3, 2), (3, 1), (2, 1)]
    assert [step_facing(a, b) for a, b in pairwise(steps)] == [Facing.UP] * 3 + [
        Facing.LEFT
    ]
    assert facing_toward((2, 1), (2, 2), Facing.LEFT) is Facing.DOWN
    assert facing_toward((0, 0), (2, 2), Facing.DOWN) is Facing.DOWN
    assert facing_toward((0, 0), (2, 2), Facing.UP) is Facing.RIGHT
    assert facing_toward((0, 0), (2, 2), None) is Facing.RIGHT
    assert facing_toward((1, 1), (1, 1), Facing.UP) is Facing.UP


def test_facing_toward_the_nearest_enemy():
    # Equidistant enemies: the first of the scenario wins, even if it is farther along the grid.
    assert facing_toward_nearest((2, 2), [(2, 0), (0, 2)], None) is Facing.UP
    assert facing_toward_nearest((2, 2), [(0, 2), (2, 0)], None) is Facing.LEFT
    assert facing_toward_nearest((2, 2), [(4, 2), (2, 3)], Facing.UP) is Facing.DOWN
    assert facing_toward_nearest((2, 2), [], Facing.UP) is Facing.DOWN


@pytest.mark.parametrize(
    ("attacker", "direction"),
    [
        ((2, 3), Direction.FRONT),
        ((3, 3), Direction.FRONT),
        ((1, 2), Direction.SIDE),
        ((3, 1), Direction.SIDE),
        ((4, 3), Direction.SIDE),
        ((2, 1), Direction.BACK),
        ((3, 0), Direction.BACK),
        ((2, 2), Direction.FRONT),
    ],
)
def test_hit_direction_on_wiegraf(attacker, direction):
    assert hit_direction(attacker, (2, 2), Facing.DOWN) is direction


def test_hit_direction_follows_the_facing():
    assert hit_direction((2, 3), (2, 2), Facing.UP) is Direction.BACK
    assert hit_direction((1, 2), (2, 2), Facing.LEFT) is Direction.FRONT
    assert hit_direction((3, 2), (2, 2), Facing.LEFT) is Direction.BACK
