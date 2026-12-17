import { describe, expect, it } from "vitest";
import {
  addBoard,
  hasObstacle,
  moveUnit,
  nextFacing,
  paintElevation,
  readBoard,
  placeZone,
  removeBoard,
  resizeBoard,
  setTeam,
  toggleObstacle,
  turnUnit,
  zoneAt,
  type Doc,
} from "./edit";

const scenario: Doc = {
  format: 2,
  id: "skirmish",
  name: "Skirmish",
  board: {
    width: 4,
    height: 3,
    obstacles: [
      [1, 0],
      [3, 2],
    ],
    elevation: [
      [0, 0, 0, 0],
      [0, 1, 2, 0],
      [0, 0, 0, 3],
    ],
    zones: [
      { zone: "fire", cell: [0, 2], turns: null },
      { zone: "mud", cell: [2, 2], turns: 3 },
    ],
  },
  units: [
    { id: "knight", unit: "knight", team: "player", position: [0, 0] },
    {
      id: "goblin",
      unit: "goblin",
      team: "opponent",
      position: [3, 1],
      facing: "left",
    },
  ],
  reserve: [{ id: "archer", unit: "archer", team: "opponent" }],
};

const bare: Doc = {
  ...scenario,
  board: { width: 4, height: 3 },
};

const board = (data: Doc) => data.board as Record<string, unknown>;
const unit = (data: Doc, list: "units" | "reserve", index: number) =>
  (data[list] as Doc[])[index];

/** Every edit leaves its input as it was. */
function pure<T>(data: Doc, run: (data: Doc) => T): T {
  const before = JSON.stringify(data);
  const result = run(data);
  expect(JSON.stringify(data)).toBe(before);
  return result;
}

describe("resizeBoard", () => {
  it("drops what falls outside and says how much", () => {
    const { data, dropped } = pure(scenario, (d) => resizeBoard(d, 3, 2));
    expect(board(data)).toEqual({
      width: 3,
      height: 2,
      obstacles: [[1, 0]],
      elevation: [
        [0, 0, 0],
        [0, 1, 2],
      ],
      zones: [],
    });
    expect(dropped).toEqual({ obstacles: 1, zones: 2 });
  });

  it("keeps the units where they were, outside or not", () => {
    const { data } = resizeBoard(scenario, 3, 1);
    expect(unit(data, "units", 1).position).toEqual([3, 1]);
  });

  it("fills the new cells with elevation 0", () => {
    const { data, dropped } = resizeBoard(scenario, 5, 4);
    expect(board(data).elevation).toEqual([
      [0, 0, 0, 0, 0],
      [0, 1, 2, 0, 0],
      [0, 0, 0, 3, 0],
      [0, 0, 0, 0, 0],
    ]);
    expect(dropped).toEqual({ obstacles: 0, zones: 0 });
  });

  it("takes the elevation away when nothing but zeros is left", () => {
    const { data } = resizeBoard(scenario, 1, 1);
    expect(board(data)).not.toHaveProperty("elevation");
  });

  it("does not make an elevation out of nothing", () => {
    const { data } = resizeBoard(bare, 6, 6);
    expect(board(data)).toEqual({ width: 6, height: 6 });
  });

  it("leaves a scenario without a board as it is", () => {
    const flat: Doc = { id: "x", units: [] };
    expect(resizeBoard(flat, 3, 3)).toEqual({
      data: flat,
      dropped: { obstacles: 0, zones: 0 },
    });
  });
});

describe("paintElevation", () => {
  it("sets the value on every cell", () => {
    const data = pure(scenario, (d) =>
      paintElevation(
        d,
        [
          [0, 0],
          [1, 0],
          [3, 2],
        ],
        5,
      ),
    );
    expect(board(data).elevation).toEqual([
      [5, 5, 0, 0],
      [0, 1, 2, 0],
      [0, 0, 0, 5],
    ]);
  });

  it("makes the elevation on the first value that is not 0", () => {
    const data = paintElevation(bare, [[2, 1]], 4);
    expect(board(data).elevation).toEqual([
      [0, 0, 0, 0],
      [0, 0, 4, 0],
      [0, 0, 0, 0],
    ]);
  });

  it("takes it away when every cell is 0 again", () => {
    const flat = paintElevation(bare, [[2, 1]], 4);
    const data = paintElevation(flat, [[2, 1]], 0);
    expect(board(data)).toEqual({ width: 4, height: 3 });
  });

  it("does not make an elevation by painting 0", () => {
    expect(paintElevation(bare, [[2, 1]], 0)).toBe(bare);
  });

  it("is the same data when nothing changes", () => {
    expect(paintElevation(scenario, [[1, 1]], 1)).toBe(scenario);
  });
});

describe("toggleObstacle", () => {
  it("puts an obstacle on a free cell and takes it off again", () => {
    const placed = pure(scenario, (d) => toggleObstacle(d, [2, 0]));
    expect(hasObstacle(placed, [2, 0])).toBe(true);
    expect(board(placed).obstacles).toEqual([
      [1, 0],
      [3, 2],
      [2, 0],
    ]);
    const removed = toggleObstacle(placed, [1, 0]);
    expect(board(removed).obstacles).toEqual([
      [3, 2],
      [2, 0],
    ]);
  });

  it("starts the list when the board has none", () => {
    const data = toggleObstacle(bare, [0, 0]);
    expect(board(data).obstacles).toEqual([[0, 0]]);
  });
});

describe("placeZone", () => {
  it("puts a zone on a cell, with the turns it lasts", () => {
    const data = pure(scenario, (d) => placeZone(d, [1, 1], "fire", 2));
    expect(zoneAt(data, [1, 1])).toBe("fire");
    expect(board(data).zones).toContainEqual({
      zone: "fire",
      cell: [1, 1],
      turns: 2,
    });
  });

  it("writes null turns for a zone that stays", () => {
    const data = placeZone(bare, [1, 1], "fire", null);
    expect(board(data).zones).toEqual([
      { zone: "fire", cell: [1, 1], turns: null },
    ]);
  });

  it("takes the same zone away when it is placed again", () => {
    const data = placeZone(scenario, [0, 2], "fire", null);
    expect(zoneAt(data, [0, 2])).toBeNull();
    expect(board(data).zones).toEqual([
      { zone: "mud", cell: [2, 2], turns: 3 },
    ]);
  });

  it("has one zone on a cell: another zone takes its place", () => {
    const data = placeZone(scenario, [2, 2], "fire", null);
    expect(board(data).zones).toEqual([
      { zone: "fire", cell: [0, 2], turns: null },
      { zone: "fire", cell: [2, 2], turns: null },
    ]);
  });
});

describe("units", () => {
  it("moves a unit to a cell, or off the board", () => {
    const moved = pure(scenario, (d) => moveUnit(d, "units", 0, [2, 1]));
    expect(unit(moved, "units", 0).position).toEqual([2, 1]);
    const unplaced = moveUnit(moved, "units", 0, null);
    expect(unit(unplaced, "units", 0)).toEqual({
      id: "knight",
      unit: "knight",
      team: "player",
    });
  });

  it("leaves the other units alone", () => {
    const moved = moveUnit(scenario, "units", 0, [2, 1]);
    expect(unit(moved, "units", 1)).toBe(unit(scenario, "units", 1));
  });

  it("turns a unit, or lets it face the nearest enemy", () => {
    const turned = pure(scenario, (d) => turnUnit(d, "units", 0, "down"));
    expect(unit(turned, "units", 0).facing).toBe("down");
    const free = turnUnit(turned, "units", 1, null);
    expect(unit(free, "units", 1)).not.toHaveProperty("facing");
  });

  it("changes the team of a unit of either list", () => {
    const first = pure(scenario, (d) => setTeam(d, "units", 0, "opponent"));
    expect(unit(first, "units", 0).team).toBe("opponent");
    const reserve = setTeam(scenario, "reserve", 0, "player");
    expect(unit(reserve, "reserve", 0).team).toBe("player");
  });

  it("does nothing for a unit that is not there", () => {
    expect(moveUnit(scenario, "units", 9, [0, 0])).toBe(scenario);
    expect(turnUnit(scenario, "reserve", 4, "up")).toBe(scenario);
    expect(setTeam(scenario, "units", 2, "player")).toBe(scenario);
  });
});

describe("nextFacing", () => {
  it("goes a quarter clockwise", () => {
    expect(nextFacing("up")).toBe("right");
    expect(nextFacing("right")).toBe("down");
    expect(nextFacing("down")).toBe("left");
    expect(nextFacing("left")).toBe("up");
  });

  it("starts at up for a unit that has no facing", () => {
    expect(nextFacing(null)).toBe("up");
  });
});

describe("removeBoard and addBoard", () => {
  it("removing the board takes every position with it", () => {
    const data = pure(scenario, removeBoard);
    expect(data).not.toHaveProperty("board");
    expect(unit(data, "units", 0)).toEqual({
      id: "knight",
      unit: "knight",
      team: "player",
    });
    expect(unit(data, "units", 1)).toEqual({
      id: "goblin",
      unit: "goblin",
      team: "opponent",
      facing: "left",
    });
  });

  it("adding a board makes an 8 by 6 one with every unit unplaced", () => {
    const flat = removeBoard(scenario);
    const data = pure(flat, (d) => addBoard(d));
    expect(data.board).toEqual({ width: 8, height: 6 });
    expect(unit(data, "units", 0)).not.toHaveProperty("position");
  });

  it("adds a board of the size asked", () => {
    expect(addBoard(removeBoard(scenario), 5, 4).board).toEqual({
      width: 5,
      height: 4,
    });
  });
});

describe("readBoard", () => {
  it("reads the board as the editor draws it", () => {
    expect(readBoard(scenario)).toEqual(board(scenario));
  });

  it("is null without a board, or without a size", () => {
    expect(readBoard(null)).toBeNull();
    expect(readBoard({ id: "x" })).toBeNull();
    expect(readBoard({ board: { height: 3 } })).toBeNull();
    expect(readBoard({ board: { width: "4", height: 3 } })).toBeNull();
    expect(readBoard({ board: { width: 0, height: 3 } })).toBeNull();
    expect(readBoard({ board: { width: 2.5, height: 3 } })).toBeNull();
  });

  it("leaves out what is not a cell, and what is not a zone on one", () => {
    const messy: Doc = {
      board: {
        width: 3,
        height: 2,
        obstacles: [[1, 0], "x", null, [2], [0.5, 1], [1, 1]],
        zones: [{ zone: "fire" }, 7, { zone: "fire", cell: [1, 1], turns: 2 }],
        elevation: [["a", 2], 5],
      },
    };
    expect(readBoard(messy)).toEqual({
      width: 3,
      height: 2,
      obstacles: [
        [1, 0],
        [1, 1],
      ],
      elevation: [
        [0, 2, 0],
        [0, 0, 0],
      ],
      zones: [{ zone: "fire", cell: [1, 1], turns: 2 }],
    });
  });

  it("lets the edits go on with the entries that are right", () => {
    const messy: Doc = {
      board: { width: 3, height: 2, obstacles: [[1, 0], "x"], zones: [null] },
    };
    expect(hasObstacle(messy, [1, 0])).toBe(true);
    expect(board(toggleObstacle(messy, [2, 1])).obstacles).toEqual([
      [1, 0],
      [2, 1],
    ]);
    expect(zoneAt(messy, [0, 0])).toBeNull();
    expect(resizeBoard(messy, 1, 1).dropped).toEqual({
      obstacles: 1,
      zones: 0,
    });
  });
});
