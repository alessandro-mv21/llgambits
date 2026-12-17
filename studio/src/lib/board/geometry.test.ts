import { describe, expect, it } from "vitest";
import {
  cellAt,
  cellKey,
  cellsBetween,
  cellRect,
  elevationTint,
  groupByCell,
  inside,
  layoutFor,
  neighbour,
  type Cell,
} from "./geometry";

describe("layoutFor", () => {
  it("fits the biggest square cell and centres the board", () => {
    const layout = layoutFor(4, 3, { w: 440, h: 400 });
    // 440 / 4 = 110 and 400 / 3 = 133: the width decides, then 64 caps it.
    expect(layout.size).toBe(64);
    expect(layout.left).toBe((440 - 4 * 64) / 2);
    expect(layout.top).toBe((400 - 3 * 64) / 2);
    expect(layout.width).toBe(440);
    expect(layout.height).toBe(400);
  });

  it("takes the smaller of the two fits, whole pixels", () => {
    expect(layoutFor(10, 10, { w: 500, h: 400 }).size).toBe(40);
    expect(layoutFor(10, 10, { w: 449, h: 900 }).size).toBe(44);
  });

  it("never goes under 24 px, and then the board overflows", () => {
    const layout = layoutFor(20, 20, { w: 300, h: 300 });
    expect(layout.size).toBe(24);
    expect(layout.left).toBe(0);
    expect(layout.top).toBe(0);
    expect(layout.width).toBe(480);
    expect(layout.height).toBe(480);
  });

  it("never goes over 64 px", () => {
    expect(layoutFor(2, 2, { w: 2000, h: 2000 }).size).toBe(64);
  });
});

describe("cellRect and cellAt", () => {
  const layout = layoutFor(5, 4, { w: 400, h: 300 });

  it("find each other again for every cell", () => {
    for (let y = 0; y < 4; y++) {
      for (let x = 0; x < 5; x++) {
        const rect = cellRect([x, y], layout);
        expect(rect.width).toBe(layout.size);
        expect(rect.height).toBe(layout.size);
        const middle = {
          x: rect.x + rect.width / 2,
          y: rect.y + rect.height / 2,
        };
        expect(cellAt(middle, layout)).toEqual([x, y]);
        expect(cellAt({ x: rect.x, y: rect.y }, layout)).toEqual([x, y]);
      }
    }
  });

  it("puts row 0 at the top and column 0 on the left", () => {
    const first = cellRect([0, 0], layout);
    const next = cellRect([1, 1], layout);
    expect(next.x).toBe(first.x + layout.size);
    expect(next.y).toBe(first.y + layout.size);
  });

  it("gives none outside the board, the margins included", () => {
    const last = cellRect([4, 3], layout);
    expect(cellAt({ x: last.x + layout.size, y: last.y }, layout)).toBeNull();
    expect(cellAt({ x: last.x, y: last.y + layout.size }, layout)).toBeNull();
    expect(cellAt({ x: layout.left - 1, y: layout.top }, layout)).toBeNull();
    expect(cellAt({ x: layout.left, y: layout.top - 1 }, layout)).toBeNull();
  });
});

describe("neighbour", () => {
  it("steps one cell, up being y - 1 as in the engine", () => {
    const cell: Cell = [2, 2];
    expect(neighbour(cell, "up", 5, 5)).toEqual([2, 1]);
    expect(neighbour(cell, "down", 5, 5)).toEqual([2, 3]);
    expect(neighbour(cell, "left", 5, 5)).toEqual([1, 2]);
    expect(neighbour(cell, "right", 5, 5)).toEqual([3, 2]);
  });

  it("gives none past an edge", () => {
    expect(neighbour([0, 0], "up", 5, 4)).toBeNull();
    expect(neighbour([0, 0], "left", 5, 4)).toBeNull();
    expect(neighbour([4, 3], "right", 5, 4)).toBeNull();
    expect(neighbour([4, 3], "down", 5, 4)).toBeNull();
  });
});

describe("elevationTint", () => {
  it("runs from 0 on the flat to 1 on the highest cell", () => {
    expect(elevationTint(0, 4)).toBe(0);
    expect(elevationTint(2, 4)).toBe(0.5);
    expect(elevationTint(4, 4)).toBe(1);
  });

  it("is 0 on a flat board and keeps to the range otherwise", () => {
    expect(elevationTint(0, 0)).toBe(0);
    expect(elevationTint(3, 0)).toBe(0);
    expect(elevationTint(-1, 4)).toBe(0);
    expect(elevationTint(9, 4)).toBe(1);
  });
});

describe("groupByCell", () => {
  it("groups by cell and keeps the order inside a group", () => {
    const items = [
      { id: "a", cell: [1, 2] as Cell },
      { id: "b", cell: [0, 0] as Cell },
      { id: "c", cell: [1, 2] as Cell },
    ];
    const groups = groupByCell(items, (item) => item.cell);
    expect(groups.get(cellKey([1, 2]))?.map((item) => item.id)).toEqual([
      "a",
      "c",
    ]);
    expect(groups.get(cellKey([0, 0]))?.map((item) => item.id)).toEqual(["b"]);
    expect(groups.get(cellKey([2, 1]))).toBeUndefined();
  });
});

describe("inside", () => {
  it("tells the cells of the board from the others", () => {
    expect(inside([0, 0], 4, 3)).toBe(true);
    expect(inside([3, 2], 4, 3)).toBe(true);
    expect(inside([4, 2], 4, 3)).toBe(false);
    expect(inside([3, 3], 4, 3)).toBe(false);
    expect(inside([-1, 0], 4, 3)).toBe(false);
    expect(inside([0, -1], 4, 3)).toBe(false);
  });
});

describe("cellsBetween", () => {
  it("is empty from a cell to itself", () => {
    expect(cellsBetween([2, 2], [2, 2])).toEqual([]);
  });

  it("gives the end for a neighbour", () => {
    expect(cellsBetween([2, 2], [3, 2])).toEqual([[3, 2]]);
    expect(cellsBetween([2, 2], [1, 1])).toEqual([[1, 1]]);
  });

  it("leaves no gap on a straight line, either way", () => {
    expect(cellsBetween([0, 1], [4, 1])).toEqual([
      [1, 1],
      [2, 1],
      [3, 1],
      [4, 1],
    ]);
    expect(cellsBetween([3, 3], [3, 0])).toEqual([
      [3, 2],
      [3, 1],
      [3, 0],
    ]);
  });

  it("follows a slanting line cell by cell", () => {
    const path = cellsBetween([0, 0], [5, 2]);
    expect(path.at(-1)).toEqual([5, 2]);
    let previous: Cell = [0, 0];
    for (const cell of path) {
      expect(Math.abs(cell[0] - previous[0])).toBeLessThanOrEqual(1);
      expect(Math.abs(cell[1] - previous[1])).toBeLessThanOrEqual(1);
      previous = cell;
    }
    expect(path).toHaveLength(5);
  });
});
