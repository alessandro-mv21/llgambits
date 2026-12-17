import { describe, expect, it } from "vitest";
import { defaultToken } from "../presentation/look";
import { sceneUnits } from "./scene.svelte";

const look = (unit: { id: string; name: string }) =>
  defaultToken({ id: unit.id, name: unit.name }, 0);
const named = (id: string, name: string, model: string | null = null) => ({
  index: 0,
  id,
  name,
  team: null,
  model,
  position: null,
  facing: null,
  values: {},
  sources: {},
  problems: [],
});
const views = {
  units: [
    named("knight", "Iron Knight", "knight"),
    named("archer", "Ash Archer", "archer"),
  ],
  reserve: [named("scout", "Scout", "goblin")],
};
const entry = (id: string, extra: Record<string, unknown> = {}) => ({
  id,
  team: "player",
  ...extra,
});
const summary = (data: Record<string, unknown>, from = views) =>
  sceneUnits(data, from, look).map(({ path, name, model }) => ({
    path,
    name,
    model,
  }));

describe("sceneUnits", () => {
  it("takes the names and models from the server's view of the same unit", () => {
    const data = {
      units: [entry("knight", { unit: "knight" }), entry("archer")],
      reserve: [entry("scout")],
    };
    expect(summary(data)).toEqual([
      { path: "units[0]", name: "Iron Knight", model: "knight" },
      { path: "units[1]", name: "Ash Archer", model: "archer" },
      { path: "reserve[0]", name: "Scout", model: "goblin" },
    ]);
  });

  it("reads a unit added since the view from its own entry", () => {
    const data = {
      units: [
        entry("knight"),
        entry("archer"),
        entry("rogue", { name: "Rogue", unit: "thief" }),
        entry(""),
      ],
    };
    expect(summary(data).slice(2)).toEqual([
      { path: "units[2]", name: "Rogue", model: "thief" },
      { path: "units[3]", name: "Unit 4", model: null },
    ]);
  });

  it("does not give a unit the name of the one that was at its place", () => {
    const removed = { units: [entry("archer")] };
    expect(summary(removed)).toEqual([
      { path: "units[0]", name: "archer", model: null },
    ]);
    const reordered = { units: [entry("archer"), entry("knight")] };
    expect(summary(reordered).map((unit) => unit.name)).toEqual([
      "archer",
      "knight",
    ]);
  });

  it("reads the entries alone before the server has answered", () => {
    expect(
      summary(
        { units: [entry("knight", { name: "Sir Knight" })] },
        null as never,
      ),
    ).toEqual([{ path: "units[0]", name: "Sir Knight", model: null }]);
  });

  it("takes position, facing and team from the entry, and ignores what is malformed", () => {
    const data = {
      units: [
        entry("a", { position: [1, 2], facing: "left", team: "opponent" }),
        entry("b", { position: [1], facing: "sideways", team: "green" }),
        entry("c", { position: "1,2" }),
        "not a unit",
        null,
        entry("d", { position: [0.5, 1] }),
      ],
    };
    const units = sceneUnits(data, null, look);
    expect(units.map((unit) => unit.id)).toEqual(["a", "b", "c", "d"]);
    expect(units.map((unit) => unit.position)).toEqual([
      [1, 2],
      null,
      null,
      null,
    ]);
    expect(units.map((unit) => unit.facing)).toEqual([
      "left",
      null,
      null,
      null,
    ]);
    expect(units.map((unit) => unit.team)).toEqual([
      "opponent",
      "player",
      "player",
      "player",
    ]);
  });

  it("gives none when the lists are not lists", () => {
    expect(sceneUnits({ units: "x", reserve: 3 }, null, look)).toEqual([]);
    expect(sceneUnits(null, null, look)).toEqual([]);
  });
});
