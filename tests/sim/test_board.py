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
