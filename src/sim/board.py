"""Grid geometry: positions, board bounds, obstacles, distances, reachable cells and paths."""

import heapq
from collections.abc import Mapping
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

        The center itself is not part of the cross: only the four arms are.
        Pure geometry, like ball: obstacles and units are ignored, cells
        outside the board are left out.

        Args:
            center: The cell at the middle of the cross, excluded.
            radius: How many cells each arm reaches; 0 gives no cell.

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
        cells.discard(center)
        return sorted(
            (c for c in cells if self.in_bounds(c)),
            key=lambda c: (distance(center, c), c.y, c.x),
        )

    def shortest_path(
        self,
        start: BoardPosition,
        end: BoardPosition,
        blocked: AbstractSet[BoardPosition] = frozenset(),
        costs: Mapping[BoardPosition, int] | None = None,
    ) -> tuple[BoardPosition, ...] | None:
        """Find a cheapest path of orthogonal steps between two cells.

        The cost of a path is the sum of the costs of the cells it enters;
        with no costs it is the number of steps. Among paths of equal cost it
        returns the one found first, whose steps come first in the order of
        neighbors (up, down, left, right), so the result is always the same
        for the same board.

        Args:
            start: The cell where the path begins; it is never treated as
                blocked.
            end: The cell where the path ends.
            blocked: Cells that the path cannot enter or cross, in addition to
                the obstacles; typically the cells of other units.
            costs: Cost of entering each cell, at least 1; cells not listed
                cost 1.

        Returns:
            The cells entered in order, start excluded and end included; empty
            if end is start. None if end is outside the board, blocked or
            unreachable.
        """
        if end == start:
            return ()
        if not self.in_bounds(end) or end in blocked or end in self.obstacles:
            return None
        _, parents = _cheapest_paths(self, start, blocked, costs or {}, end=end)
        if end not in parents:
            return None
        path = [end]
        while (cell := parents[path[-1]]) != start:
            path.append(cell)
        return tuple(reversed(path))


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
    max_cost: int,
    blocked: AbstractSet[BoardPosition] = frozenset(),
    costs: Mapping[BoardPosition, int] | None = None,
) -> dict[BoardPosition, int]:
    """Find every cell reachable with paths costing at most max_cost.

    Paths cannot enter the board's obstacles or the blocked cells, nor leave
    the board; their cost is the sum of the costs of the cells they enter,
    so with no costs it is their number of steps.

    Args:
        board: The board that bounds the search and provides the obstacles.
        start: The cell where paths begin; it is never treated as blocked.
        max_cost: The maximum cost of a path.
        blocked: Cells that paths cannot enter or cross, in addition to the
            board's obstacles; typically the cells of other units.
        costs: Cost of entering each cell, at least 1; cells not listed
            cost 1.

    Returns:
        A mapping from each reachable cell to the cost of its cheapest path.
        The start is included with cost 0.
    """
    reached, _ = _cheapest_paths(board, start, blocked, costs or {}, max_cost=max_cost)
    return reached


def _cheapest_paths(
    board: Board,
    start: BoardPosition,
    blocked: AbstractSet[BoardPosition],
    costs: Mapping[BoardPosition, int],
    *,
    max_cost: int | None = None,
    end: BoardPosition | None = None,
) -> tuple[dict[BoardPosition, int], dict[BoardPosition, BoardPosition]]:
    """Find the cheapest paths from a cell: Dijkstra's algorithm on the grid.

    Cells are settled in order of cost, ties in the order they were first
    reached, so with equal costs the search behaves like a breadth-first
    search and its results do not depend on anything but the board.

    Args:
        board: The board that bounds the search and provides the obstacles.
        start: The cell where paths begin; it is never treated as blocked.
        blocked: Cells that paths cannot enter, besides the obstacles.
        costs: Cost of entering each cell; cells not listed cost 1.
        max_cost: Paths costing more are not followed; None for no limit.
        end: The search stops once this cell is settled; None to search
            every reachable cell.

    Returns:
        The cost of the cheapest path to each settled cell, start included
        with 0, and the previous cell of that path for each of them, start
        being its own.
    """
    best = {start: 0}
    parents = {start: start}
    settled: dict[BoardPosition, int] = {}
    # (cost, order of insertion, cell): the order breaks ties deterministically
    frontier = [(0, 0, start)]
    pushed = 1
    while frontier:
        cost, _, current = heapq.heappop(frontier)
        if current in settled:
            continue
        settled[current] = cost
        if current == end:
            break
        for neighbor in board.neighbors(current):
            if neighbor in blocked or neighbor in board.obstacles:
                continue
            new_cost = cost + costs.get(neighbor, 1)
            if max_cost is not None and new_cost > max_cost:
                continue
            if new_cost < best.get(neighbor, new_cost + 1):
                best[neighbor] = new_cost
                parents[neighbor] = current
                heapq.heappush(frontier, (new_cost, pushed, neighbor))
                pushed += 1
    return settled, {cell: parents[cell] for cell in settled}
