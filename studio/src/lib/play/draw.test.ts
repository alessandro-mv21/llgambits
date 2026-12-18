import { describe, expect, it } from "vitest";
import { defaultToken, type ResolvedBadge } from "../presentation/look";
import { battleView, unitInBattle } from "./battle.fixture";
import { drawUnits } from "./draw";

const burn: ResolvedBadge = { colour: "#d4552f", label: "BUR", icon: null };
const looks = {
  token: (unit: { id: string; name: string }) =>
    defaultToken({ id: unit.id, name: unit.name }, 0),
  badge: () => burn,
};

describe("drawUnits", () => {
  const units = battleView().state.units;
  const drawn = drawUnits(battleView(), looks);

  it("keeps the units in the order of the battle", () => {
    expect(drawn.map((d) => d.unit.id)).toEqual(["knight", "goblin"]);
  });

  it("gives the hit points and the name a screen reader says", () => {
    expect(drawn[0].hp).toEqual({ value: 40, max: 40 });
    expect(drawn[1].hp).toEqual({ value: 12, max: 20 });
    expect(drawn[0].label).toBe("Iron Knight, player");
  });

  it("gives the resources a token draws", () => {
    expect(drawn[0].resources).toEqual([{ value: 2, max: 3 }]);
    expect(drawn[1].resources).toEqual([]);
  });

  it("marks only the unit in turn as active", () => {
    expect(drawn.map((d) => d.active)).toEqual([true, false]);
    const over = battleView();
    over.state.turn = null;
    expect(drawUnits(over, looks).some((d) => d.active)).toBe(false);
  });

  it("makes a badge of each status, with its charges", () => {
    expect(drawn[0].badges).toEqual([]);
    expect(drawn[1].badges).toEqual([{ look: burn, count: 2, label: "Burn" }]);
  });

  it("says that a unit charges, and what, in its label", () => {
    expect(drawn[1].charging).toBe(true);
    expect(drawn[1].label).toBe("Goblin, opponent, charging Fireball");
    expect(drawn[0].charging).toBe(false);
  });

  it("marks a KO unit and says so in its label", () => {
    const view = battleView();
    view.state.units = [unitInBattle({ hp: 0, status: "ko" }), units[1]];
    const [knight] = drawUnits(view, looks);
    expect(knight.ko).toBe(true);
    expect(knight.label).toBe("Iron Knight, player, KO");
  });
});
