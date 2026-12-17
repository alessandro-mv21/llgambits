"""Dumps the cells the engine computes for reach and areas.

Run with `uv run python -m tests.studio.area_fixture`. The frontend commits
the output as `studio/src/lib/forms/area.fixture.json`, and its preview of a
skill's reach and area is tested against it, so that the preview cannot drift
from `src.engine.space`.
"""

import json
from typing import Any

from src.engine.defs.base import Cell
from src.engine.space import Grid, ball, cross

SIZE = 9
"""Cells on each side of the grid the preview draws."""

ORIGIN: Cell = (SIZE // 2, SIZE // 2)
"""Cell of the user in the preview: the centre."""

TARGETS: tuple[Cell, ...] = ((4, 4), (0, 0), (8, 4), (2, 7))
"""Cells the areas are computed at: the centre, a corner and two others."""

RADII = (0, 1, 2)
"""Radii of a ball or a cross the fixture covers."""


def _cells(cells: list[Cell]) -> list[list[int]]:
    return [list(cell) for cell in cells]


def engine_cells() -> dict[str, Any]:
    """Computes the cells of the reach and of every area on a 9 by 9 grid.

    The `point` area is the aimed cell and the `all` area is every cell of
    the grid, which `src.engine.targeting.area_cells` says in one line each;
    `ball` and `cross` come from `src.engine.space`.

    Returns:
        `size` and `origin` of the grid; `reach`, the cells a skill can be
        aimed at for each `max_distance` from 0 to the largest on the grid
        (`space.ball` around the origin); and `areas`, the cells of every
        shape and radius at each target. A cell is `[x, y]`.
    """
    grid = Grid(SIZE, SIZE, frozenset(), ((0,) * SIZE,) * SIZE)
    whole = [(x, y) for y in range(SIZE) for x in range(SIZE)]
    reach = [
        {"max_distance": limit, "cells": _cells(ball(grid, ORIGIN, limit))}
        for limit in range(SIZE)
    ]
    areas = []
    for target in TARGETS:
        shapes: list[tuple[str, int, list[Cell]]] = [("point", 0, [target])]
        for radius in RADII:
            shapes.append(("ball", radius, ball(grid, target, radius)))
            shapes.append(("cross", radius, cross(grid, target, radius)))
        shapes.append(("all", 0, whole))
        areas.extend(
            {
                "shape": shape,
                "radius": radius,
                "target": list(target),
                "cells": _cells(cells),
            }
            for shape, radius, cells in shapes
        )
    return {"size": SIZE, "origin": list(ORIGIN), "reach": reach, "areas": areas}


def main() -> None:
    """Prints the fixture as JSON on standard output."""
    print(json.dumps(engine_cells(), indent=2))


if __name__ == "__main__":
    main()
