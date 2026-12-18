/**
 * Where the cells of a board are on the screen.
 *
 * The board is drawn in pixels with row 0 at the top and column 0 on the
 * left, as the engine counts: `up` is `y - 1` and `right` is `x + 1`.
 */
import type { Facing } from "../content/types";

/** Degrees to turn an arrow drawn pointing up so that it points the way a unit faces. */
export const TURN: Record<Facing, number> = {
  up: 0,
  right: 90,
  down: 180,
  left: 270,
};

/** The way each arrow key turns a unit or moves a selection. */
export const ARROW_FACING: Record<string, Facing> = {
  ArrowUp: "up",
  ArrowDown: "down",
  ArrowLeft: "left",
  ArrowRight: "right",
};

/** A cell, `[x, y]`. */
export type Cell = [number, number];

/** A point in the board's drawing, in pixels. */
export interface Point {
  x: number;
  y: number;
}

/** A rectangle in the board's drawing, in pixels. */
export interface Rect extends Point {
  width: number;
  height: number;
}

/** Where a board of `columns` by `rows` cells is drawn. */
export interface Layout {
  /** Side of a cell in pixels. */
  size: number;
  columns: number;
  rows: number;
  /** Where the board starts: its left edge in the drawing. */
  left: number;
  /** Where the board starts: its top edge in the drawing. */
  top: number;
  /** Width of the whole drawing: the available room, or the board if it needs more. */
  width: number;
  /** Height of the whole drawing, likewise. */
  height: number;
}

/** The smallest cell: under it a cell is too small to hit or to read. */
export const MIN_CELL = 24;
/** The biggest cell: over it a small board looks lost. */
export const MAX_CELL = 64;

/**
 * Lays a board out in the room it has.
 *
 * The cell is the biggest whole-pixel square that lets the whole board fit,
 * kept between 24 and 64 px, and the board is centred. A board that does not
 * fit at 24 px keeps that size and the drawing grows past the room, for the
 * container to scroll.
 *
 * Args:
 *   columns: Cells across.
 *   rows: Cells down.
 *   available: Room in pixels.
 */
export function layoutFor(
  columns: number,
  rows: number,
  available: { w: number; h: number },
): Layout {
  const fit = Math.floor(Math.min(available.w / columns, available.h / rows));
  const size = Math.min(MAX_CELL, Math.max(MIN_CELL, fit));
  const width = Math.max(available.w, columns * size);
  const height = Math.max(available.h, rows * size);
  return {
    size,
    columns,
    rows,
    left: (width - columns * size) / 2,
    top: (height - rows * size) / 2,
    width,
    height,
  };
}

/** The rectangle of a cell. */
export function cellRect(cell: Cell, layout: Layout): Rect {
  return {
    x: layout.left + cell[0] * layout.size,
    y: layout.top + cell[1] * layout.size,
    width: layout.size,
    height: layout.size,
  };
}

/** The cell under a point; null if the point is outside the board. */
export function cellAt(point: Point, layout: Layout): Cell | null {
  const x = Math.floor((point.x - layout.left) / layout.size);
  const y = Math.floor((point.y - layout.top) / layout.size);
  if (x < 0 || y < 0 || x >= layout.columns || y >= layout.rows) return null;
  return [x, y];
}

/** The cell next to another one in a direction; null at the edge of the board. */
export function neighbour(
  cell: Cell,
  direction: Facing,
  width: number,
  height: number,
): Cell | null {
  const [x, y] = cell;
  const next: Cell =
    direction === "up"
      ? [x, y - 1]
      : direction === "down"
        ? [x, y + 1]
        : direction === "left"
          ? [x - 1, y]
          : [x + 1, y];
  return inside(next, width, height) ? next : null;
}

/** Whether a cell is on a board of `width` by `height` cells. */
export function inside(cell: Cell, width: number, height: number): boolean {
  return cell[0] >= 0 && cell[1] >= 0 && cell[0] < width && cell[1] < height;
}

/**
 * The cells a straight line crosses from one cell to another (Bresenham), so
 * that a fast pointer leaves no gap in a stroke.
 *
 * Args:
 *   from: Where the line starts.
 *   to: Where it ends.
 *
 * Returns:
 *   The cells after `from` up to and including `to`, in order; none if they
 *   are the same cell.
 */
export function cellsBetween(from: Cell, to: Cell): Cell[] {
  const [dx, dy] = [Math.abs(to[0] - from[0]), -Math.abs(to[1] - from[1])];
  const [sx, sy] = [from[0] < to[0] ? 1 : -1, from[1] < to[1] ? 1 : -1];
  const cells: Cell[] = [];
  let [x, y] = from;
  let error = dx + dy;
  while (x !== to[0] || y !== to[1]) {
    const doubled = 2 * error;
    if (doubled >= dy) {
      error += dy;
      x += sx;
    }
    if (doubled <= dx) {
      error += dx;
      y += sy;
    }
    cells.push([x, y]);
  }
  return cells;
}

/**
 * How strongly to tint a cell for its elevation, from 0 (flat or lower) to 1
 * (the highest cell of the board).
 *
 * Args:
 *   value: The elevation of the cell.
 *   max: The highest elevation on the board; 0 or less for a flat board.
 */
export function elevationTint(value: number, max: number): number {
  if (max <= 0) return 0;
  return Math.min(1, Math.max(0, value / max));
}

/** A cell as a key for a map or a set: `"x,y"`. */
export function cellKey(cell: Cell): string {
  return `${cell[0]},${cell[1]}`;
}

/**
 * Groups items by the cell they are on.
 *
 * Args:
 *   items: What to group.
 *   cellOf: The cell of an item.
 *
 * Returns:
 *   The groups by `cellKey`, each in the order of `items`.
 */
export function groupByCell<T>(
  items: T[],
  cellOf: (item: T) => Cell,
): Map<string, T[]> {
  const groups = new Map<string, T[]>();
  for (const item of items) {
    const key = cellKey(cellOf(item));
    groups.set(key, [...(groups.get(key) ?? []), item]);
  }
  return groups;
}
