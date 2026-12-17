import { describe, expect, it } from "vitest";
import { modelGives, useModelsValue } from "./overrides";

const model = {
  name: "Fighter",
  stats: { attack: 20, resistances: { fire: 10 } },
  skills: ["attack"],
  passives: [],
  resources: { ap: { max: 8 }, rage: {} },
};

describe("modelGives", () => {
  it("says which values the model has", () => {
    const gives = (path: string) => modelGives(model, path);
    expect(gives("name")).toBe(true);
    expect(gives("stats.attack")).toBe(true);
    expect(gives("stats.resistances.fire")).toBe(true);
    expect(gives("skills")).toBe(true);
    expect(gives("resources.ap.max")).toBe(true);
  });

  it("says no for what the model leaves out, or leaves empty", () => {
    const gives = (path: string) => modelGives(model, path);
    expect(gives("stats.defence")).toBe(false);
    expect(gives("stats.resistances.ice")).toBe(false);
    expect(gives("passives")).toBe(false);
    expect(gives("resources.ap.start")).toBe(false);
    expect(gives("resources.rage.max")).toBe(false);
    // The scenario's own: no model gives them.
    expect(gives("hp")).toBe(false);
    expect(gives("boss")).toBe(false);
  });

  it("gives nothing without a model", () => {
    expect(modelGives(null, "name")).toBe(false);
  });
});

describe("useModelsValue", () => {
  const scenario = {
    id: "s",
    units: [
      { id: "a", name: "A" },
      {
        id: "b",
        stats: { attack: 3, resistances: { fire: 5, ice: 5 } },
        resources: { ap: { max: 3, start: 1 }, rage: { max: 2 } },
      },
    ],
  };

  it("takes the key out of the entry and leaves the rest", () => {
    expect(useModelsValue(scenario, "units[0]", "name")).toEqual({
      ...scenario,
      units: [{ id: "a" }, scenario.units[1]],
    });
  });

  it("takes out the parents that are left empty, but not the others", () => {
    const stats = (data: unknown) =>
      (data as typeof scenario).units[1] as Record<string, unknown>;
    const noAttack = useModelsValue(scenario, "units[1]", "stats.attack");
    expect(stats(noAttack).stats).toEqual({ resistances: { fire: 5, ice: 5 } });
    const noFire = useModelsValue(
      noAttack,
      "units[1]",
      "stats.resistances.fire",
    );
    const noIce = useModelsValue(noFire, "units[1]", "stats.resistances.ice");
    expect("stats" in stats(noIce)).toBe(false);
    const noMax = useModelsValue(scenario, "units[1]", "resources.rage.max");
    expect(stats(noMax).resources).toEqual({ ap: { max: 3, start: 1 } });
  });

  it("is the same data when the entry has no such value", () => {
    expect(useModelsValue(scenario, "units[0]", "stats.attack")).toBe(scenario);
  });
});
