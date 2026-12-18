/**
 * What the board editor does to a scenario, as pure functions on its raw data.
 *
 * Each function takes the scenario as the file holds it (a plain object) and
 * returns a new one that shares everything it did not touch; the data given is
 * never changed, and a function that has nothing to do returns it as it came,
 * so that an edit of nothing is not an edit. The data is not validated
 * against the engine's rules: a unit on top of an obstacle, or outside the
 * board, is the engine's to report as a problem. Its shape is only read as far
 * as an edit needs: an obstacle that is not a cell and a zone that is not a
 * zone on a cell are dropped when an edit rewrites the list they are in.
 *
 * Optional values the engine reads as "none" (a unit's `position` and
 * `facing`, a board's `elevation`) are left out of the data instead of being
 * written as null, so the file stays as small as it can be.
 */
import type { BoardDef, Facing, Team } from "../content/types";
import { isDoc, type Doc } from "../editor/document.svelte";
import { remove, set } from "../forms/paths";
import type { Cell } from "../board/geometry";

export type { Doc };

/** The lists of a scenario that hold units. */
export type UnitList = "units" | "reserve";

/** What a smaller board lost. */
export interface Dropped {
  obstacles: number;
  zones: number;
}

/** The way a unit faces after a click on its handle, going clockwise. */
const CLOCKWISE: readonly Facing[] = ["up", "right", "down", "left"];

const board = (data: Doc): Doc | null =>
  isDoc(data.board) ? data.board : null;

const list = (value: unknown): unknown[] => (Array.isArray(value) ? value : []);

const same = (a: Cell, b: Cell) => a[0] === b[0] && a[1] === b[1];

/** Whether a cell lies on a board of a size. */
const within = ([x, y]: Cell, width: number, height: number) =>
  x >= 0 && x < width && y >= 0 && y < height;

/** Whether a value is a cell: a pair of whole numbers. */
export const isCell = (value: unknown): value is Cell =>
  Array.isArray(value) &&
  value.length === 2 &&
  value.every((part) => Number.isInteger(part));

/** A zone placed on the board. */
type Placed = { zone: string; cell: Cell; turns: number | null };

/** The obstacles of the board, in the order of the file; what is not a cell is skipped. */
function obstaclesOf(data: Doc): Cell[] {
  return list(board(data)?.obstacles).filter(isCell);
}

/** The zones of the board, in the order of the file; what is not a zone on a cell is skipped. */
function zonesOf(data: Doc): Placed[] {
  return list(board(data)?.zones).filter(
    (entry): entry is Placed =>
      isDoc(entry) && typeof entry.zone === "string" && isCell(entry.cell),
  );
}

const isSize = (value: unknown): value is number =>
  typeof value === "number" && Number.isInteger(value) && value >= 1;

/**
 * The board of a scenario as the editor draws it.
 *
 * The data is whatever the file holds (the JSON view can write anything), so
 * what is not a cell is left out and an elevation that is not a number counts
 * as 0.
 *
 * Args:
 *   data: The scenario.
 *
 * Returns:
 *   The board; null if the scenario has none, or its width or height is not a
 *   whole number of at least 1.
 */
export function readBoard(data: Doc | null): BoardDef | null {
  const raw = data === null ? null : board(data);
  if (data === null || raw === null) return null;
  const { width, height } = raw;
  if (!isSize(width) || !isSize(height)) return null;
  return {
    width,
    height,
    obstacles: obstaclesOf(data),
    elevation:
      raw.elevation == null ? null : reshape(raw.elevation, width, height),
    zones: zonesOf(data),
  };
}

/** The elevation of every cell of a size, from a grid that may be of another. */
function reshape(grid: unknown, width: number, height: number): number[][] {
  const rows = list(grid);
  return Array.from({ length: height }, (_, y) => {
    const row = list(rows[y]);
    return Array.from({ length: width }, (_, x) => {
      const value = Number(row[x] ?? 0);
      return Number.isFinite(value) ? value : 0;
    });
  });
}

/** Writes the elevation of the board, or takes it away when every cell is 0. */
function withElevation(data: Doc, grid: number[][]): Doc {
  const flat = grid.every((row) => row.every((value) => value === 0));
  return flat
    ? remove(data, ["board", "elevation"])
    : set(data, ["board", "elevation"], grid);
}

/**
 * Gives the board another size.
 *
 * The elevation keeps its cells and has 0 on the new ones. The obstacles and
 * the zones that fall outside are dropped. The units keep their positions
 * even when the board no longer has them: the engine reports them, and the
 * editor shows them as outside the board, instead of losing where they were.
 *
 * Args:
 *   data: The scenario.
 *   width: Columns of the new board.
 *   height: Rows of the new board.
 *
 * Returns:
 *   The new scenario and what was dropped; both unchanged if the scenario has
 *   no board.
 */
export function resizeBoard(
  data: Doc,
  width: number,
  height: number,
): { data: Doc; dropped: Dropped } {
  const current = board(data);
  if (current === null) return { data, dropped: { obstacles: 0, zones: 0 } };
  const obstacles = obstaclesOf(data).filter((cell) =>
    within(cell, width, height),
  );
  const zones = zonesOf(data).filter(({ cell }) => within(cell, width, height));
  const dropped = {
    obstacles: obstaclesOf(data).length - obstacles.length,
    zones: zonesOf(data).length - zones.length,
  };
  let next: Doc = { ...data, board: { ...current, width, height } };
  if ("obstacles" in current)
    next = set(next, ["board", "obstacles"], obstacles);
  if ("zones" in current) next = set(next, ["board", "zones"], zones);
  if (current.elevation != null) {
    next = withElevation(next, reshape(current.elevation, width, height));
  }
  return { data: next, dropped };
}

/**
 * Sets the elevation of cells.
 *
 * The elevation is made when the first value that is not 0 is painted, and
 * taken away when every cell is 0 again.
 *
 * Args:
 *   data: The scenario.
 *   cells: The cells to paint.
 *   value: The elevation they get.
 */
export function paintElevation(data: Doc, cells: Cell[], value: number): Doc {
  const current = board(data);
  if (current === null) return data;
  const width = Number(current.width);
  const height = Number(current.height);
  const grid = reshape(current.elevation, width, height);
  let changed = false;
  for (const [x, y] of cells) {
    if (!within([x, y], width, height) || grid[y][x] === value) continue;
    grid[y][x] = value;
    changed = true;
  }
  return changed ? withElevation(data, grid) : data;
}

/** Whether the board has an obstacle on a cell. */
export function hasObstacle(data: Doc, cell: Cell): boolean {
  return obstaclesOf(data).some((other) => same(other, cell));
}

/** Puts an obstacle on a cell that has none, and takes it off one that has. */
export function toggleObstacle(data: Doc, cell: Cell): Doc {
  if (board(data) === null) return data;
  const obstacles = obstaclesOf(data);
  return set(
    data,
    ["board", "obstacles"],
    hasObstacle(data, cell)
      ? obstacles.filter((other) => !same(other, cell))
      : [...obstacles, cell],
  );
}

/** The id of the zone on a cell of the board; null where there is none. */
export function zoneAt(data: Doc, cell: Cell): string | null {
  return zonesOf(data).find((zone) => same(zone.cell, cell))?.zone ?? null;
}

/**
 * Puts a zone on a cell, or takes it off if the cell already has that zone.
 * A cell has at most one zone, so another zone is replaced where it stands.
 *
 * Args:
 *   data: The scenario.
 *   cell: The cell.
 *   zone: Id of the zone.
 *   turns: How many turns it lasts; null for a zone that stays.
 */
export function placeZone(
  data: Doc,
  cell: Cell,
  zone: string,
  turns: number | null,
): Doc {
  if (board(data) === null) return data;
  const zones = zonesOf(data);
  const here = zones.findIndex((other) => same(other.cell, cell));
  const placed = { zone, cell, turns };
  const next =
    here < 0
      ? [...zones, placed]
      : zones[here].zone === zone
        ? zones.filter((_, i) => i !== here)
        : zones.map((other, i) => (i === here ? placed : other));
  return set(data, ["board", "zones"], next);
}

/**
 * Puts a unit on a cell, or off the board.
 *
 * Args:
 *   data: The scenario.
 *   group: The list the unit is in.
 *   index: Its place in the list.
 *   cell: Where it starts; null for no position.
 *
 * Returns:
 *   The new scenario; the same one if the unit is not there.
 */
export function moveUnit(
  data: Doc,
  group: UnitList,
  index: number,
  cell: Cell | null,
): Doc {
  return setUnitField(data, group, index, "position", cell ?? undefined);
}

/**
 * Turns a unit.
 *
 * Args:
 *   data: The scenario.
 *   group: The list the unit is in.
 *   index: Its place in the list.
 *   facing: The way it faces; null to face the nearest enemy.
 */
export function turnUnit(
  data: Doc,
  group: UnitList,
  index: number,
  facing: Facing | null,
): Doc {
  return setUnitField(data, group, index, "facing", facing ?? undefined);
}

/** Changes the side a unit fights for. */
export function setTeam(
  data: Doc,
  group: UnitList,
  index: number,
  team: Team,
): Doc {
  return setUnitField(data, group, index, "team", team);
}

function setUnitField(
  data: Doc,
  group: UnitList,
  index: number,
  field: string,
  value: unknown,
): Doc {
  if (!isDoc(list(data[group])[index])) return data;
  return set(data, [group, index, field], value);
}

/** The way a unit faces after a quarter turn clockwise; up for one that faces none. */
export function nextFacing(facing: Facing | null): Facing {
  if (facing === null) return "up";
  return CLOCKWISE[(CLOCKWISE.indexOf(facing) + 1) % CLOCKWISE.length];
}

/** Takes the positions off every unit: a scenario with no board has none. */
function unplace(data: Doc): Doc {
  let next = data;
  for (const group of ["units", "reserve"] as const) {
    list(data[group]).forEach((_, index) => {
      next = remove(next, [group, index, "position"]);
    });
  }
  return next;
}

/** Takes the board away, and with it the position of every unit. */
export function removeBoard(data: Doc): Doc {
  return unplace(remove(data, ["board"]));
}

/**
 * Gives the scenario an empty board, with every unit unplaced.
 *
 * Args:
 *   data: The scenario.
 *   width: Columns.
 *   height: Rows.
 */
export function addBoard(data: Doc, width = 8, height = 6): Doc {
  return unplace(set(data, ["board"], { width, height }));
}
