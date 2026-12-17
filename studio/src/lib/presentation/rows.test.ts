import { describe, expect, it } from "vitest";
import {
  lookKey,
  removeLook,
  sectionOf,
  setLookField,
  unusedLooks,
  type Known,
} from "./rows";

const arena = {
  section: "scenario_units",
  scenario: "arena",
  id: "pippo",
} as const;

describe("setLookField", () => {
  it("sets a field of a look, making the look and what holds it", () => {
    expect(
      setLookField(
        { format: 1 },
        { section: "units", id: "knight" },
        "shape",
        "square",
      ),
    ).toEqual({ format: 1, units: { knight: { shape: "square" } } });
    expect(setLookField({ format: 1 }, arena, "initials", "PP")).toEqual({
      format: 1,
      scenario_units: { arena: { pippo: { initials: "PP" } } },
    });
  });

  it("takes a field out for the default, and the look and the scenario's map when none is left", () => {
    const doc = {
      format: 1,
      units: { knight: { shape: "square", colour: "#112233" } },
      scenario_units: {
        arena: { pippo: { initials: "PP" }, bruto: { icon: "ghost" } },
      },
    };
    const knight = { section: "units", id: "knight" } as const;
    expect(setLookField(doc, knight, "shape", undefined).units).toEqual({
      knight: { colour: "#112233" },
    });
    const bare = setLookField(doc, arena, "initials", undefined);
    expect(bare.scenario_units).toEqual({
      arena: { bruto: { icon: "ghost" } },
    });
    expect(
      setLookField(bare, { ...arena, id: "bruto" }, "icon", undefined)
        .scenario_units,
    ).toEqual({});
  });

  it("leaves the document as it is when the field has the value already", () => {
    const doc = { format: 1, units: { knight: { shape: "square" } } };
    expect(
      setLookField(doc, { section: "units", id: "knight" }, "shape", "square"),
    ).toBe(doc);
    expect(
      setLookField(doc, { section: "units", id: "goblin" }, "shape", undefined),
    ).toBe(doc);
  });
});

describe("removeLook", () => {
  it("takes a look out and leaves the others", () => {
    const doc = { format: 1, zones: { lava: { colour: "#112233" }, ice: {} } };
    expect(removeLook(doc, { section: "zones", id: "lava" }).zones).toEqual({
      ice: {},
    });
  });
});

describe("lookKey and sectionOf", () => {
  it("name a look and the section of a kind", () => {
    expect(lookKey({ section: "units", id: "knight" })).toBe("units/knight");
    expect(lookKey(arena)).toBe("scenario_units/arena/pippo");
    expect(sectionOf("statuses")).toBe("statuses");
    expect(sectionOf("skills")).toBeNull();
    expect(sectionOf("presentation")).toBeNull();
  });
});

describe("unusedLooks", () => {
  const known: Known = {
    ids: {
      units: new Set(["knight"]),
      statuses: new Set(["burn"]),
      elements: new Set(),
      zones: new Set(),
    },
    units: { arena: new Set(["pippo"]), cellar: undefined },
    scenarios: new Set(["arena", "cellar"]),
  };

  it("finds the looks whose content is not in the project, in the file's order", () => {
    const doc = {
      format: 1,
      units: { knight: {}, ghost: {} },
      statuses: { burn: {}, chill: {} },
      zones: { lava: {} },
      scenario_units: {
        arena: { pippo: {}, nobody: {} },
        gone: { pippo: {} },
      },
    };
    expect(unusedLooks(doc, known).map(lookKey)).toEqual([
      "units/ghost",
      "statuses/chill",
      "zones/lava",
      "scenario_units/arena/nobody",
      "scenario_units/gone/pippo",
    ]);
  });

  it("does not call a scenario's units unused while it does not know them", () => {
    const doc = { format: 1, scenario_units: { cellar: { anyone: {} } } };
    expect(unusedLooks(doc, known)).toEqual([]);
    expect(unusedLooks(null, known)).toEqual([]);
  });
});
