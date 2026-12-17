/**
 * The cells a skill reaches and covers, for the preview of a skill form.
 *
 * Display only: the rules are the engine's (`space.ball`, `space.cross`,
 * `targeting.area_cells`), and `area.fixture.json`, which the engine's own
 * cells are dumped to, is what keeps this file honest (`area.test.ts`). The
 * preview draws a grid without obstacles or elevation, so the vertical limits
 * of a skill are not shown.
 */

/** A cell of the preview grid, `[x, y]`, with y growing downwards. */
export type Cell = readonly [x: number, y: number];

/** The shapes of an area, as the skill schema names them. */
export type AreaShape = "point" | "ball" | "cross" | "all";

/** Cells on each side of the preview grid. */
export const GRID_SIZE = 9;

/** The cell of the user: the centre of the preview grid. */
export const USER: Cell = [4, 4];

function distance(a: Cell, b: Cell): number {
  return Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]);
}

function grid(): Cell[] {
  return Array.from({ length: GRID_SIZE * GRID_SIZE }, (_, i): Cell => [
    i % GRID_SIZE,
    Math.floor(i / GRID_SIZE),
  ]);
}

/**
 * Lists the cells a skill can be aimed at.
 *
 * Args:
 *   maxDistance: Farthest cell it can be aimed at, in steps from the user.
 *
 * Returns:
 *   The cells of the grid at most that far from the user, the user's own
 *   included.
 */
export function reachCells(maxDistance: number): Cell[] {
  return grid().filter((cell) => distance(USER, cell) <= maxDistance);
}

/**
 * Lists the cells a skill covers when it is aimed at a cell.
 *
 * Args:
 *   shape: `point` is the aimed cell alone; `ball` every cell within `radius`
 *     steps of it, itself included; `cross` the four straight lines of
 *     `radius` cells that leave it, itself excluded; `all` the whole grid.
 *   radius: How far a ball or a cross reaches.
 *   target: The aimed cell.
 *
 * Returns:
 *   The cells on the grid.
 */
export function areaCells(
  shape: AreaShape,
  radius: number,
  target: Cell,
): Cell[] {
  switch (shape) {
    case "point":
      return [target];
    case "ball":
      return grid().filter((cell) => distance(target, cell) <= radius);
    case "cross":
      return grid().filter(
        (cell) =>
          (cell[0] === target[0] || cell[1] === target[1]) &&
          distance(target, cell) >= 1 &&
          distance(target, cell) <= radius,
      );
    case "all":
      return grid();
  }
}
