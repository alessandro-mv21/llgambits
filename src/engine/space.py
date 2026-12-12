"""Space: the grid with its elevation, distances, areas, paths and facing.

Cells are `(x, y)` with x growing to the right and y growing downwards. Every
function is pure and integer-only, and every list it returns has a defined
order: cells by distance, then y, then x, and neighbors up, down, left, right.
"""

import heapq
from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Self

from src.engine.defs.base import Cell, Direction, Facing
from src.engine.defs.scenario import BoardDef

_NEIGHBOR_OFFSETS = ((0, -1), (0, 1), (-1, 0), (1, 0))
"""Offsets `(dx, dy)` of the neighbors of a cell: up, down, left, right."""

_FACING_VECTORS = {
    Facing.UP: (0, -1),
    Facing.DOWN: (0, 1),
    Facing.LEFT: (-1, 0),
    Facing.RIGHT: (1, 0),
}
"""Vector `(vx, vy)` of every facing."""


@dataclass(frozen=True)
class Grid:
    """Rectangular grid of cells with fixed obstacles and elevations.

    Obstacles block the movement of units but not skills. Elevation limits the
    steps of a unit (see `cheapest_paths`) and nothing else here. A grid never
    changes during a battle, so a deep copy of it is the grid itself: copies of
    a battle state share it.

    Attributes:
        width: Number of columns.
        height: Number of rows.
        obstacles: Cells nobody can enter.
        elevation: Elevation of every cell, one row for each y, so that the
            elevation of `(x, y)` is `elevation[y][x]`.
    """

    width: int
    height: int
    obstacles: frozenset[Cell]
    elevation: tuple[tuple[int, ...], ...]

    def __deepcopy__(self, memo: dict[int, Any] | None = None) -> Self:
        """Returns the grid itself, which is safe to share.

        Args:
            memo: Objects already copied, unused.

        Returns:
            This same object.
        """
        return self

    @classmethod
    def from_board(cls, board: BoardDef) -> Grid:
        """Builds the grid of a board definition.

        Args:
            board: Board of a scenario.

        Returns:
            The grid with the board's obstacles; every elevation is 0 if the
            board gives none.
        """
        if board.elevation is None:
            elevation = ((0,) * board.width,) * board.height
        else:
            elevation = tuple(tuple(row) for row in board.elevation)
        return cls(
            board.width,
            board.height,
            frozenset(board.obstacles),
            elevation,
        )

    def inside(self, cell: Cell) -> bool:
        """Tells whether a cell is on the grid.

        Args:
            cell: Cell to check.

        Returns:
            True if both coordinates are within the grid, obstacles included.
        """
        x, y = cell
        return 0 <= x < self.width and 0 <= y < self.height

    def height_at(self, cell: Cell) -> int:
        """Gives the elevation of a cell.

        Args:
            cell: A cell of the grid.

        Returns:
            The elevation of the cell.
        """
        return self.elevation[cell[1]][cell[0]]

    def neighbors(self, cell: Cell) -> list[Cell]:
        """Lists the cells next to a cell, obstacles included.

        Args:
            cell: Cell whose neighbors are wanted.

        Returns:
            The orthogonal neighbors that are on the grid, in the order up,
            down, left, right.
        """
        x, y = cell
        candidates = ((x + dx, y + dy) for dx, dy in _NEIGHBOR_OFFSETS)
        return [candidate for candidate in candidates if self.inside(candidate)]


def distance(a: Cell, b: Cell) -> int:
    """Computes the Manhattan distance between two cells.

    Args:
        a: First cell.
        b: Second cell.

    Returns:
        The number of orthogonal steps between the cells, ignoring obstacles
        and elevation.
    """
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def by_distance(center: Cell, cells: Iterable[Cell]) -> list[Cell]:
    """Sorts cells from the nearest to a center.

    Args:
        center: Cell the distance is measured from.
        cells: Cells to sort.

    Returns:
        The cells ordered by distance from the center, then y, then x.
    """
    return sorted(cells, key=lambda cell: (distance(center, cell), cell[1], cell[0]))


def ball(grid: Grid, center: Cell, radius: int) -> list[Cell]:
    """Lists the cells within a distance of a center.

    Args:
        grid: Grid the cells must be on.
        center: Center of the area.
        radius: Largest distance from the center.

    Returns:
        The cells of the grid at most `radius` away from the center, the
        center and the obstacles included, ordered as in `by_distance`.
    """
    cx, cy = center
    cells = (
        (x, y)
        for y in range(cy - radius, cy + radius + 1)
        for x in range(cx - radius, cx + radius + 1)
    )
    return by_distance(
        center,
        (
            cell
            for cell in cells
            if grid.inside(cell) and distance(center, cell) <= radius
        ),
    )


def cross(grid: Grid, center: Cell, radius: int) -> list[Cell]:
    """Lists the cells in line with a center, up to a distance.

    Args:
        grid: Grid the cells must be on.
        center: Center of the area.
        radius: Largest distance from the center.

    Returns:
        The cells of the grid on the same row or column as the center, at
        most `radius` away and not the center itself, obstacles included,
        ordered as in `by_distance`.
    """
    cx, cy = center
    cells = (
        (cx + dx * step, cy + dy * step)
        for dx, dy in _NEIGHBOR_OFFSETS
        for step in range(1, radius + 1)
    )
    return by_distance(center, (cell for cell in cells if grid.inside(cell)))


@dataclass(frozen=True)
class Route:
    """Cheapest way to a cell.

    Attributes:
        cost: Sum of the costs of the cells entered.
        path: Cells entered in order, the start excluded and the destination
            included.
    """

    cost: int
    path: tuple[Cell, ...]


def _can_step(
    grid: Grid, here: Cell, there: Cell, jump: int, blocked: Collection[Cell]
) -> bool:
    """Tells whether a unit can step from a cell to a neighbor.

    Args:
        grid: Grid of the battle.
        here: Cell the step starts from.
        there: Neighbor on the grid the step ends in.
        jump: Largest elevation difference of a step.
        blocked: Cells that cannot be entered besides the obstacles.

    Returns:
        True if `there` is neither an obstacle nor blocked and the elevation
        difference, in absolute value, is at most `jump`.
    """
    return (
        there not in grid.obstacles
        and there not in blocked
        and abs(grid.height_at(there) - grid.height_at(here)) <= jump
    )


def cheapest_paths(
    grid: Grid,
    start: Cell,
    *,
    max_cost: int,
    jump: int,
    blocked: Collection[Cell],
    cost: Callable[[Cell], int],
) -> dict[Cell, Route]:
    """Finds the cheapest path to every cell a unit can reach.

    This is Dijkstra's algorithm. The frontier is a heap of `(cost, order of
    insertion, cell)`, so equal costs are settled in the order they were first
    reached; a cell is settled the first time it leaves the heap; a neighbor
    is updated only by a strictly lower cost. With equal costs the search thus
    behaves like a breadth-first search over neighbors in the order up, down,
    left, right, and its results depend on nothing but the grid.

    A step is possible if the cell is on the grid, is not an obstacle nor
    blocked, the elevation difference, in absolute value, is at most `jump`,
    and the total cost stays within `max_cost`. Climbing costs nothing more:
    the cost of a step is that of the cell entered.

    Args:
        grid: Grid of the battle.
        start: Cell the paths begin from; it is never treated as blocked and
            its elevation is not limited.
        max_cost: Largest total cost of a path.
        jump: Largest elevation difference, up or down, of a step.
        blocked: Cells that paths cannot enter or cross, in addition to the
            obstacles; typically those of other units.
        cost: Cost of entering a cell, at least 1.

    Returns:
        The route to every reachable cell, the start excluded, in the order
        the cells were settled.
    """
    best = {start: 0}
    parents: dict[Cell, Cell] = {}
    settled: dict[Cell, int] = {}
    frontier = [(0, 0, start)]
    pushed = 1
    while frontier:
        total, _, current = heapq.heappop(frontier)
        if current in settled:
            continue
        settled[current] = total
        for neighbor in grid.neighbors(current):
            if not _can_step(grid, current, neighbor, jump, blocked):
                continue
            new_total = total + cost(neighbor)
            if new_total > max_cost or new_total >= best.get(neighbor, new_total + 1):
                continue
            best[neighbor] = new_total
            parents[neighbor] = current
            heapq.heappush(frontier, (new_total, pushed, neighbor))
            pushed += 1
    routes: dict[Cell, Route] = {}
    for cell, total in settled.items():
        if cell == start:
            continue
        path = [cell]
        while (previous := parents[path[-1]]) != start:
            path.append(previous)
        routes[cell] = Route(total, tuple(reversed(path)))
    return routes


def path_problem(
    grid: Grid,
    start: Cell,
    path: Sequence[Cell],
    *,
    movement: int,
    jump: int,
    blocked: Collection[Cell],
    cost: Callable[[Cell], int],
) -> str | None:
    """Checks a path chosen by a player.

    The steps are checked in order and the first problem is returned; the
    total cost is checked last. For each step the checks are: the cell is next
    to the previous one, is on the board, is not an obstacle, is not blocked,
    its climb is within `jump`, and it was not visited before (the start
    counts as visited).

    Args:
        grid: Grid of the battle.
        start: Cell the path begins from.
        path: Cells entered in order, the start excluded.
        movement: Largest total cost allowed.
        jump: Largest elevation difference, up or down, of a step.
        blocked: Cells occupied by other units.
        cost: Cost of entering a cell.

    Returns:
        A message such as `step 2: (2, 1) is not next to (0, 1)`, with cells
        written `(x, y)` and steps counted from 1, or None if the path is
        valid. An empty path is valid.
    """
    visited = {start}
    previous = start
    total = 0
    for number, cell in enumerate(path, start=1):
        label = f"step {number}: {_text(cell)}"
        if distance(previous, cell) != 1:
            return f"{label} is not next to {_text(previous)}"
        if not grid.inside(cell):
            return f"{label} is outside the board"
        if cell in grid.obstacles:
            return f"{label} is an obstacle"
        if cell in blocked:
            return f"{label} is occupied"
        climb = abs(grid.height_at(cell) - grid.height_at(previous))
        if climb > jump:
            return (
                f"step {number}: the climb to {_text(cell)} is {climb}, jump is {jump}"
            )
        if cell in visited:
            return f"{label} is visited twice"
        visited.add(cell)
        total += cost(cell)
        previous = cell
    if total > movement:
        return f"the path costs {total}, movement is {movement}"
    return None


def _text(cell: Cell) -> str:
    """Writes a cell as `(x, y)`."""
    return f"({cell[0]}, {cell[1]})"


def step_facing(a: Cell, b: Cell) -> Facing:
    """Gives the facing of a unit that steps between two neighbor cells.

    Args:
        a: Cell the step starts from.
        b: Cell the step ends in, next to `a`.

    Returns:
        The direction of the step.
    """
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx:
        return Facing.RIGHT if dx > 0 else Facing.LEFT
    return Facing.DOWN if dy > 0 else Facing.UP


def facing_toward(position: Cell, cell: Cell, current: Facing | None) -> Facing | None:
    """Gives the facing of a unit turning toward a cell.

    The longer axis of the displacement wins, in the direction of its sign.
    On an exact diagonal the unit keeps its facing if it already looks in one
    of the two directions of the diagonal, otherwise it picks the horizontal
    one.

    Args:
        position: Cell of the unit.
        cell: Cell to look at.
        current: Present facing of the unit, if any.

    Returns:
        The new facing; `current` if the cell is the unit's own.
    """
    dx, dy = cell[0] - position[0], cell[1] - position[1]
    if dx == 0 and dy == 0:
        return current
    horizontal = Facing.RIGHT if dx > 0 else Facing.LEFT
    vertical = Facing.DOWN if dy > 0 else Facing.UP
    if abs(dx) > abs(dy):
        return horizontal
    if abs(dy) > abs(dx):
        return vertical
    return current if current in (horizontal, vertical) else horizontal


def facing_toward_nearest(
    position: Cell, enemies: Sequence[Cell], current: Facing | None
) -> Facing:
    """Gives the facing of a unit turning toward the nearest enemy.

    Args:
        position: Cell of the unit.
        enemies: Cells of the enemies on the field, in the order of the
            scenario.
        current: Present facing of the unit, if any.

    Returns:
        The facing toward the nearest enemy as in `facing_toward`, where
        equidistant enemies are chosen in the order given; down if there is
        no enemy.
    """
    if not enemies:
        return Facing.DOWN
    nearest = min(enemies, key=lambda enemy: distance(position, enemy))
    return facing_toward(position, nearest, current) or Facing.DOWN


def hit_direction(attacker: Cell, target: Cell, facing: Facing) -> Direction:
    """Tells where a hit comes from, relative to the facing of its target.

    With d the attacker's cell minus the target's and v the vector of the
    facing, `ahead` is d . v and `aside` is |dx * vy - dy * vx|. The hit is in
    front if ahead >= aside, behind if -ahead > aside, from the side
    otherwise. A hit from the target's own cell is in front.

    Args:
        attacker: Cell of the unit using the skill.
        target: Cell of the unit hit.
        facing: Facing of the target.

    Returns:
        The direction of the hit.
    """
    dx, dy = attacker[0] - target[0], attacker[1] - target[1]
    vx, vy = _FACING_VECTORS[facing]
    ahead = dx * vx + dy * vy
    aside = abs(dx * vy - dy * vx)
    if ahead >= aside:
        return Direction.FRONT
    if -ahead > aside:
        return Direction.BACK
    return Direction.SIDE
