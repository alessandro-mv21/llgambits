import { describe, expect, it } from "vitest";
import { areaCells, reachCells, type Cell } from "./area";
import fixture from "./area.fixture.json";

/** Cells in a fixed order, so that two lists can be compared as sets. */
function sorted(cells: readonly (readonly number[])[]): number[][] {
  return cells
    .map((cell) => [...cell])
    .sort((a, b) => a[1] - b[1] || a[0] - b[0]);
}

describe("reachCells", () => {
  it.each(fixture.reach)(
    "matches the engine at max distance $max_distance",
    ({ max_distance, cells }) => {
      expect(sorted(reachCells(max_distance))).toEqual(sorted(cells));
    },
  );

  it("is the user alone at distance 0 and stays on the grid beyond it", () => {
    expect(reachCells(0)).toEqual([[4, 4]]);
    expect(reachCells(30)).toHaveLength(81);
  });
});

describe("areaCells", () => {
  it.each(fixture.areas)(
    "matches the engine for $shape $radius at $target",
    ({ shape, radius, target, cells }) => {
      const found = areaCells(
        shape as "point" | "ball" | "cross" | "all",
        radius,
        target as unknown as Cell,
      );
      expect(sorted(found)).toEqual(sorted(cells));
    },
  );
});
