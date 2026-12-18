// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/svelte";
import { describe, expect, it } from "vitest";
import { defaultToken } from "../presentation/look";
import { battleView, unitInBattle } from "./battle.fixture";
import { drawUnits } from "./draw";
import UnitList from "./UnitList.svelte";

const teamColours = { player: "#2f7fd0", opponent: "#d4552f" };
const looks = {
  token: (unit: { id: string; name: string }) =>
    defaultToken({ id: unit.id, name: unit.name }, 0),
  badge: () => ({ colour: "#d4552f", label: "BUR", icon: null }),
};

function show(view = battleView()) {
  render(UnitList, { units: drawUnits(view, looks), teamColours });
}

describe("UnitList", () => {
  it("groups the units by team", () => {
    show();
    const player = screen.getByRole("list", { name: "Player" });
    const opponent = screen.getByRole("list", { name: "Opponent" });
    expect(within(player).queryByText("Goblin")).toBeNull();
    expect(within(player).getByText("Iron Knight")).toBeTruthy();
    expect(within(opponent).getByText("Goblin")).toBeTruthy();
  });

  it("gives the hit points as a meter and as numbers", () => {
    show();
    const goblin = screen.getByRole("listitem", { name: /Goblin/ });
    const meter = within(goblin).getByRole("meter");
    expect(meter.getAttribute("aria-valuenow")).toBe("12");
    expect(meter.getAttribute("aria-valuemax")).toBe("20");
    expect(within(goblin).getByText("12/20")).toBeTruthy();
  });

  it("lists statuses with their turns and charges, resources and the charge", () => {
    show();
    const goblin = screen.getByRole("listitem", { name: /Goblin/ });
    expect(within(goblin).getByText(/Burn/)).toBeTruthy();
    expect(within(goblin).getByText(/3 turns/)).toBeTruthy();
    expect(within(goblin).getByText(/2 charges/)).toBeTruthy();
    expect(within(goblin).getByText("Charging Fireball")).toBeTruthy();
    const knight = screen.getByRole("listitem", { name: /Iron Knight/ });
    expect(within(knight).getByText("ap 2/3")).toBeTruthy();
  });

  it("marks the unit in turn, and says when a unit is out of the field", () => {
    const view = battleView();
    view.state.units = [
      ...view.state.units,
      unitInBattle({
        id: "mage",
        name: "Mage",
        status: "reserve",
        position: null,
      }),
    ];
    show(view);
    expect(
      screen
        .getByRole("listitem", { name: /Iron Knight/ })
        .getAttribute("aria-current"),
    ).toBe("true");
    expect(
      within(screen.getByRole("listitem", { name: /Mage/ })).getByText(
        "In reserve",
      ),
    ).toBeTruthy();
  });
});
