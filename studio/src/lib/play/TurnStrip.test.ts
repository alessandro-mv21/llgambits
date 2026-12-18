// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/svelte";
import { describe, expect, it } from "vitest";
import { defaultToken } from "../presentation/look";
import { battleView } from "./battle.fixture";
import { drawUnits } from "./draw";
import TurnStrip from "./TurnStrip.svelte";

const teamColours = { player: "#2f7fd0", opponent: "#d4552f" };
const looks = {
  token: (unit: { id: string; name: string }) =>
    defaultToken({ id: unit.id, name: unit.name }, 0),
  badge: () => ({ colour: "#d4552f", label: "BUR", icon: null }),
};

function show(view = battleView()) {
  render(TurnStrip, { view, units: drawUnits(view, looks), teamColours });
  return screen.queryAllByRole("listitem");
}

describe("TurnStrip", () => {
  it("starts with the unit in turn, marked, then the coming turns in order", () => {
    const items = show();
    const names = ["Iron Knight", "Goblin", "Goblin", "Iron Knight"];
    items.forEach((item, i) => {
      expect(within(item).getByText(names[i])).toBeTruthy();
    });
    expect(items.map((item) => item.getAttribute("aria-current"))).toEqual([
      "true",
      null,
      null,
      null,
    ]);
  });

  it("shows a charge with the name of its skill, not its id", () => {
    const items = show();
    expect(within(items[2]).getByText("Fireball")).toBeTruthy();
    expect(items[2].textContent).not.toContain("charge:2");
  });

  it("says an extra turn is one", () => {
    const view = battleView();
    view.state.turn = { ...view.state.turn!, extra: true };
    const items = show(view);
    expect(items[0].textContent).toContain("extra");
  });

  it("counts the turns against the limit", () => {
    show();
    expect(screen.getByText("Turn 1 of 100")).toBeTruthy();
  });

  it("says the battle is over when no unit is in turn", () => {
    const view = battleView({ forecast: [] });
    view.state.turn = null;
    expect(show(view)).toEqual([]);
    expect(screen.getByText("The battle is over.")).toBeTruthy();
  });
});
