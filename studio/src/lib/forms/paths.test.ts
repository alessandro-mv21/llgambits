import { describe, expect, it } from "vitest";
import { formatPath, get, move, parsePath, remove, set } from "./paths";

const skill = {
  name: "Fireball",
  effects: [
    { effect: { type: "damage", power: 100 } },
    { effect: { type: "heal", power: 20 } },
  ],
  costs: [{ resource: "ap", amount: 2 }],
};

describe("parsePath", () => {
  it("reads the paths the engine reports for a problem", () => {
    expect(parsePath("effects[0].effect.power")).toEqual([
      "effects",
      0,
      "effect",
      "power",
    ]);
    expect(parsePath("board.zones[12].cell[1]")).toEqual([
      "board",
      "zones",
      12,
      "cell",
      1,
    ]);
    expect(parsePath("resources.ap.max")).toEqual(["resources", "ap", "max"]);
  });

  it("gives no steps for the whole file", () => {
    expect(parsePath("")).toEqual([]);
  });

  it("is the inverse of formatPath", () => {
    for (const text of ["effects[0].effect.power", "grid[1][2]", "name", ""]) {
      expect(formatPath(parsePath(text))).toBe(text);
    }
  });
});

describe("get", () => {
  it("follows a path and gives undefined where nothing is", () => {
    expect(get(skill, parsePath("effects[1].effect.power"))).toBe(20);
    expect(get(skill, parsePath("effects[5].effect.power"))).toBeUndefined();
    expect(get(skill, parsePath("name.length.deeper"))).toBeUndefined();
    expect(get(skill, [])).toBe(skill);
  });
});

describe("set", () => {
  it("replaces a value and shares what it did not touch", () => {
    const next = set(skill, parsePath("effects[0].effect.power"), 150);
    expect(get(next, parsePath("effects[0].effect.power"))).toBe(150);
    expect(get(skill, parsePath("effects[0].effect.power"))).toBe(100);
    expect(next.effects[1]).toBe(skill.effects[1]);
    expect(next.costs).toBe(skill.costs);
    expect(next.effects).not.toBe(skill.effects);
  });

  it("gives the same data back when the value is already there", () => {
    expect(set(skill, ["name"], "Fireball")).toBe(skill);
  });

  it("makes what is missing on the way", () => {
    expect(set({}, parsePath("area.radius"), 1)).toEqual({
      area: { radius: 1 },
    });
    expect(set({}, parsePath("cells[0]"), 3)).toEqual({ cells: [3] });
  });

  it("removes a key set to undefined", () => {
    expect(set({ a: 1, b: 2 }, ["a"], undefined)).toEqual({ b: 2 });
  });

  it("replaces the whole data on an empty path", () => {
    expect(set(skill, [], { name: "x" })).toEqual({ name: "x" });
  });
});

describe("remove", () => {
  it("takes out a key or an item", () => {
    expect(remove(skill, ["name"]).name).toBeUndefined();
    const next = remove(skill, parsePath("effects[0]"));
    expect(next.effects).toEqual([skill.effects[1]]);
    expect(next.effects[0]).toBe(skill.effects[1]);
    expect(skill.effects).toHaveLength(2);
  });

  it("changes nothing where nothing is", () => {
    expect(remove(skill, parsePath("effects[7]"))).toBe(skill);
    expect(remove(skill, parsePath("area.radius"))).toBe(skill);
  });
});

describe("move", () => {
  it("moves an item of a list to another place", () => {
    const next = move(skill, ["effects"], 0, 1);
    expect(next.effects).toEqual([skill.effects[1], skill.effects[0]]);
    expect(next.effects[0]).toBe(skill.effects[1]);
    expect(next.costs).toBe(skill.costs);
  });

  it("changes nothing for a place outside the list or the same place", () => {
    expect(move(skill, ["effects"], 0, 2)).toBe(skill);
    expect(move(skill, ["effects"], -1, 0)).toBe(skill);
    expect(move(skill, ["effects"], 1, 1)).toBe(skill);
    expect(move(skill, ["missing"], 0, 1)).toBe(skill);
  });
});
