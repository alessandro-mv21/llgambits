"""Grid geometry: positions, board bounds, obstacles, distances and reachable cells."""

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


# (dx, dy) of the four orthogonal neighbors: up, down, left, right
_ORTHOGONAL_OFFSETS = ((0, -1), (0, 1), (-1, 0), (1, 0))


@dataclass(frozen=True)
class Board:
    """A rectangular grid of cells with fixed obstacles.

    Obstacles never change during a battle. Units cannot cross or stop on them,
    but they do not block skills.

    Attributes:
        width: Number of columns; valid x values are 0 to width - 1.
        height: Number of rows; valid y values are 0 to height - 1.
        obstacles: Cells that units cannot enter.

    Raises:
        ValueError: If an obstacle lies outside the board.
    """

    width: int
    height: int
    obstacles: frozenset[BoardPosition] = frozenset()

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        for p in self.obstacles:
            if not self.in_bounds(p):
                raise ValueError(f"Obstacle outside the board: ({p.x}, {p.y})")

    def in_bounds(self, p: BoardPosition) -> bool:
        """Tell whether a position lies on the board.

        Args:
            p: The position to check.

        Returns:
            True if both coordinates are within the board's size.
        """
        return 0 <= p.x < self.width and 0 <= p.y < self.height

    def neighbors(self, p: BoardPosition) -> list[BoardPosition]:
        """List the orthogonally adjacent cells that lie on the board.

        Args:
            p: The cell whose neighbors are wanted.

        Returns:
            Up to four positions, in the order up, down, left, right; cells
            outside the board are left out.
        """
        candidates = [
            BoardPosition(p.x + dx, p.y + dy) for dx, dy in _ORTHOGONAL_OFFSETS
        ]
        return [c for c in candidates if self.in_bounds(c)]

    def is_blocked(self, p: BoardPosition) -> bool:
        """Tell whether a cell holds an obstacle.

        Args:
            p: The cell to check.

        Returns:
            True if p is one of the board's obstacles. Units are not considered.
        """
        return p in self.obstacles

    def ball(self, center: BoardPosition, radius: int) -> list[BoardPosition]:
        """List the cells of the board within a Manhattan distance of a cell.

        Pure geometry: obstacles and units are ignored, cells outside the board
        are left out. The center itself need not lie on the board.

        Args:
            center: The cell the distances are measured from.
            radius: The maximum distance; 0 gives only the center.

        Returns:
            The cells, ordered by distance from the center, then by row (y),
            then by column (x).

        Raises:
            ValueError: If radius is negative.
        """
        if radius < 0:
            raise ValueError(f"radius must be >= 0, got {radius}")
        cells = [
            BoardPosition(center.x + dx, center.y + dy)
            for dy in range(-radius, radius + 1)
            for dx in range(-(radius - abs(dy)), radius - abs(dy) + 1)
        ]
        return sorted(
            (c for c in cells if self.in_bounds(c)),
            key=lambda c: (distance(center, c), c.y, c.x),
        )

    def cross(self, center: BoardPosition, radius: int) -> list[BoardPosition]:
        """List the cells of the board in the row or column of a cell, up to a distance.

        Pure geometry, like ball: obstacles and units are ignored, cells
        outside the board are left out.

        Args:
            center: The cell at the middle of the cross.
            radius: How many cells each arm reaches; 0 gives only the center.

        Returns:
            The cells, ordered by distance from the center, then by row (y),
            then by column (x).

        Raises:
            ValueError: If radius is negative.
        """
        if radius < 0:
            raise ValueError(f"radius must be >= 0, got {radius}")
        cells = {
            BoardPosition(center.x + d, center.y) for d in range(-radius, radius + 1)
        }
        cells |= {
            BoardPosition(center.x, center.y + d) for d in range(-radius, radius + 1)
        }
        return sorted(
            (c for c in cells if self.in_bounds(c)),
            key=lambda c: (distance(center, c), c.y, c.x),
        )

    def shortest_path(
        self,
        start: BoardPosition,
        end: BoardPosition,
        blocked: AbstractSet[BoardPosition] = frozenset(),
    ) -> tuple[BoardPosition, ...] | None:
        """Find a shortest path of orthogonal steps between two cells.

        A breadth-first search from start that stops as soon as it reaches
        end. Among paths of equal length it returns the one whose steps come
        first in the order of neighbors (up, down, left, right), so the
        result is always the same for the same board.

        Args:
            start: The cell where the path begins; it is never treated as
                blocked.
            end: The cell where the path ends.
            blocked: Cells that the path cannot enter or cross, in addition to
                the obstacles; typically the cells of other units.

        Returns:
            The cells entered in order, start excluded and end included; empty
            if end is start. None if end is outside the board, blocked or
            unreachable.
        """
        if end == start:
            return ()
        blocked = blocked | self.obstacles
        if not self.in_bounds(end) or end in blocked:
            return None

        # parent of each visited cell, to walk back from end; start is its own
        parents = {start: start}
        frontier = deque([start])
        while frontier:
            current = frontier.popleft()
            for neighbor in self.neighbors(current):
                if neighbor in blocked or neighbor in parents:
                    continue
                parents[neighbor] = current
                if neighbor == end:
                    path = [end]
                    while (cell := parents[path[-1]]) != start:
                        path.append(cell)
                    return tuple(reversed(path))
                frontier.append(neighbor)
        return None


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

    A breadth-first search from start: paths cannot enter the board's
    obstacles or the blocked cells, nor leave the board, so the step counts
    are shortest path lengths around them.

    Args:
        board: The board that bounds the search and provides the obstacles.
        start: The cell where paths begin; it is never treated as blocked.
        max_steps: The maximum length of a path.
        blocked: Cells that paths cannot enter or cross, in addition to the
            board's obstacles; typically the cells of other units.

    Returns:
        A mapping from each reachable cell to the minimum number of steps
        needed to reach it. The start is included with 0 steps.
    """
    reachable = {start: 0}
    frontier = deque([start])
    blocked = blocked | board.obstacles

    while frontier:
        current_position = frontier.popleft()
        current_steps = reachable[current_position]

        if current_steps < max_steps:
            for neighbor in board.neighbors(current_position):
                if neighbor not in blocked and neighbor not in reachable:
                    reachable[neighbor] = current_steps + 1
                    frontier.append(neighbor)

    return reachable
