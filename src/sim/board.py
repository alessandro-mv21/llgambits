"""Grid geometry: positions, board bounds, distances and reachable cells."""

from collections import deque
from collections.abc import Set as AbstractSet
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BoardPosition:
    """A cell of the grid.

    Attributes:
        x: Column index, growing to the right from 0.
        y: Row index, growing downwards from 0.
    """

    x: int
    y: int


# (dx, dy) of the four orthogonal neighbours: up, down, left, right
_ORTHOGONAL_OFFSETS = ((0, -1), (0, 1), (-1, 0), (1, 0))


@dataclass(frozen=True)
class Board:
    """A rectangular grid of cells with no terrain.

    Attributes:
        width: Number of columns; valid x values are 0 to width - 1.
        height: Number of rows; valid y values are 0 to height - 1.
    """

    width: int
    height: int

    def in_bounds(self, p: BoardPosition) -> bool:
        """Tell whether a position lies on the board.

        Args:
            p: The position to check.

        Returns:
            True if both coordinates are within the board's size.
        """
        return 0 <= p.x < self.width and 0 <= p.y < self.height

    def neighbours(self, p: BoardPosition) -> list[BoardPosition]:
        """List the orthogonally adjacent cells that lie on the board.

        Args:
            p: The cell whose neighbours are wanted.

        Returns:
            Up to four positions, in the order up, down, left, right; cells
            outside the board are left out.
        """
        candidates = [
            BoardPosition(p.x + dx, p.y + dy) for dx, dy in _ORTHOGONAL_OFFSETS
        ]
        return [c for c in candidates if self.in_bounds(c)]


def distance(p1: BoardPosition, p2: BoardPosition) -> int:
    """Compute the Manhattan distance between two cells.

    Args:
        p1: First position.
        p2: Second position.

    Returns:
        The number of orthogonal steps between the cells, ignoring obstacles.
    """
    return abs(p1.x - p2.x) + abs(p1.y - p2.y)


def reachable_positions(
    board: Board,
    start: BoardPosition,
    max_steps: int,
    blocked: AbstractSet[BoardPosition] = frozenset(),
) -> dict[BoardPosition, int]:
    """Find every cell reachable in at most max_steps orthogonal steps.

    A breadth-first search from start: paths cannot enter blocked cells or
    leave the board, so the step counts are shortest path lengths around
    obstacles.

    Args:
        board: The board that bounds the search.
        start: The cell where paths begin; it is never treated as blocked.
        max_steps: The maximum length of a path.
        blocked: Cells that paths cannot enter or cross.

    Returns:
        A mapping from each reachable cell to the minimum number of steps
        needed to reach it. The start is included with 0 steps.
    """
    reachable = {start: 0}
    frontier = deque([start])

    while frontier:
        current_position = frontier.popleft()
        current_steps = reachable[current_position]

        if current_steps < max_steps:
            for neighbor in board.neighbours(current_position):
                if neighbor not in blocked and neighbor not in reachable:
                    reachable[neighbor] = current_steps + 1
                    frontier.append(neighbor)

    return reachable
