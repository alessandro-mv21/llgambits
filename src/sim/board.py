from collections import deque
from collections.abc import Set as AbstractSet
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BoardPosition:
    x: int
    y: int


# left, right, up, down
_ORTHOGONAL_OFFSETS = ((0, -1), (0, 1), (-1, 0), (1, 0))


@dataclass(frozen=True)
class Board:
    width: int
    height: int

    def in_bounds(self, p: BoardPosition) -> bool:
        return 0 <= p.x < self.width and 0 <= p.y < self.height

    def neighbours(self, p: BoardPosition) -> list[BoardPosition]:
        candidates = [
            BoardPosition(p.x + dx, p.y + dy) for dx, dy in _ORTHOGONAL_OFFSETS
        ]
        return [c for c in candidates if self.in_bounds(c)]


def distance(p1: BoardPosition, p2: BoardPosition) -> int:
    return abs(p1.x - p2.x) + abs(p1.y - p2.y)


def reachable_positions(
    board: Board,
    start: BoardPosition,
    max_steps: int,
    blocked: AbstractSet[BoardPosition] = frozenset(),
) -> dict[BoardPosition, int]:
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


if __name__ == "__main__":
    board = Board(5, 5)
    p1 = BoardPosition(2, 2)
    p2 = BoardPosition(4, 4)
    print(f"Distance between {p1} and {p2}: {distance(p1, p2)}")
    print(f"Neighbours of {p1}: {board.neighbours(p1)}")
    corner = BoardPosition(0, 0)
    print(f"Neighbours of {corner}: {board.neighbours(corner)}")
