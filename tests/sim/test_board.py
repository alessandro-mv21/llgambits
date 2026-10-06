import pytest

from src.sim.board import Board, BoardPosition

BOARD = Board(width=5, height=4, obstacles=frozenset({BoardPosition(2, 1)}))


def test_ball_of_radius_zero_is_the_center() -> None:
    assert BOARD.ball(BoardPosition(2, 2), 0) == [BoardPosition(2, 2)]


def test_ball_is_a_diamond_ordered_by_distance_then_row_then_column() -> None:
    assert BOARD.ball(BoardPosition(2, 2), 1) == [
        BoardPosition(2, 2),
        BoardPosition(2, 1),
        BoardPosition(1, 2),
        BoardPosition(3, 2),
        BoardPosition(2, 3),
    ]


def test_ball_includes_obstacles() -> None:
    assert BoardPosition(2, 1) in BOARD.ball(BoardPosition(2, 2), 1)


def test_ball_leaves_out_cells_outside_the_board() -> None:
    assert BOARD.ball(BoardPosition(0, 0), 2) == [
        BoardPosition(0, 0),
        BoardPosition(1, 0),
        BoardPosition(0, 1),
        BoardPosition(2, 0),
        BoardPosition(1, 1),
        BoardPosition(0, 2),
    ]


def test_ball_around_a_cell_outside_the_board() -> None:
    assert BOARD.ball(BoardPosition(-1, 0), 1) == [BoardPosition(0, 0)]


def test_large_ball_covers_the_whole_board() -> None:
    assert len(BOARD.ball(BoardPosition(2, 2), 10)) == BOARD.width * BOARD.height


def test_ball_rejects_a_negative_radius() -> None:
    with pytest.raises(ValueError, match="radius"):
        BOARD.ball(BoardPosition(0, 0), -1)


def test_cross_reaches_along_row_and_column() -> None:
    assert BOARD.cross(BoardPosition(2, 2), 2) == [
        BoardPosition(2, 2),
        BoardPosition(2, 1),
        BoardPosition(1, 2),
        BoardPosition(3, 2),
        BoardPosition(2, 3),
        BoardPosition(2, 0),
        BoardPosition(0, 2),
        BoardPosition(4, 2),
    ]


def test_cross_of_radius_zero_is_the_center() -> None:
    assert BOARD.cross(BoardPosition(1, 1), 0) == [BoardPosition(1, 1)]


def test_cross_rejects_a_negative_radius() -> None:
    with pytest.raises(ValueError, match="radius"):
        BOARD.cross(BoardPosition(0, 0), -1)


def cells(*coordinates: tuple[int, int]) -> tuple[BoardPosition, ...]:
    return tuple(BoardPosition(x, y) for x, y in coordinates)


def test_shortest_path_goes_around_obstacles_preferring_upward_steps() -> None:
    path = BOARD.shortest_path(BoardPosition(1, 1), BoardPosition(3, 1))

    assert path == cells((1, 0), (2, 0), (3, 0), (3, 1))


def test_shortest_path_avoids_blocked_cells() -> None:
    path = BOARD.shortest_path(
        BoardPosition(1, 1), BoardPosition(3, 1), blocked={BoardPosition(2, 0)}
    )

    assert path == cells((1, 2), (2, 2), (3, 2), (3, 1))


def test_shortest_path_to_the_start_is_empty() -> None:
    assert BOARD.shortest_path(BoardPosition(0, 0), BoardPosition(0, 0)) == ()


@pytest.mark.parametrize(
    "end", [BoardPosition(2, 1), BoardPosition(5, 0), BoardPosition(4, 3)]
)
def test_shortest_path_to_an_unusable_cell_is_none(end: BoardPosition) -> None:
    # an obstacle, a cell outside the board, a blocked cell
    blocked = {BoardPosition(4, 3)}

    assert BOARD.shortest_path(BoardPosition(0, 0), end, blocked) is None


def test_shortest_path_to_a_walled_cell_is_none() -> None:
    blocked = {BoardPosition(3, 3), BoardPosition(4, 2)}

    assert (
        BOARD.shortest_path(BoardPosition(0, 0), BoardPosition(4, 3), blocked) is None
    )
