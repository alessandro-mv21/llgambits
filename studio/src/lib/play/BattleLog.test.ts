// @vitest-environment jsdom
import { fireEvent, render, screen, within } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import {
  eventView,
  logGroup,
  turnStarted,
  unitInBattle,
} from "./battle.fixture";
import BattleLog from "./BattleLog.svelte";

const units = [
  unitInBattle(),
  unitInBattle({ id: "goblin", name: "Goblin", team: "opponent" }),
];

const log = [
  logGroup(
    null,
    [eventView(0, { kind: "battle_started" }), turnStarted(1, 1, "knight")],
    "Start",
  ),
  logGroup(
    0,
    [
      eventView(2, {
        kind: "knocked_out",
        text: "Goblin is knocked out",
        subject: "goblin",
        cause: "knight",
      }),
      eventView(3, {
        kind: "reaction_fired",
        text: "Last Words fires",
        log_only: true,
        data: { instance: 1, event: 2 },
      }),
      eventView(4, {
        kind: "heal",
        text: "Knight is healed",
        subject: "knight",
        reaction: 3,
        data: { amount: 5, hp: 40 },
      }),
      turnStarted(5, 2, "goblin"),
    ],
    "Strike on Goblin",
  ),
  logGroup(
    1,
    [eventView(6, { text: "Goblin hits", subject: "knight" })],
    "Ends the turn",
  ),
];

function show(over: Record<string, unknown> = {}) {
  const spies = { ongoto: vi.fn(), onunit: vi.fn() };
  render(BattleLog, { log, cursor: 2, units, ...spies, ...over } as never);
  return spies;
}

describe("BattleLog", () => {
  it("groups the commands by the turn they were given in", () => {
    show();
    const turns = screen.getAllByRole("heading", { level: 3 });
    expect(turns.map((h) => h.textContent?.trim())).toEqual([
      "Turn 1 · Iron Knight",
      "Turn 2 · Goblin",
    ]);
    expect(
      screen.getByRole("button", { name: /Strike on Goblin/ }),
    ).toBeTruthy();
  });

  it("goes to the state after a command when its group is clicked", async () => {
    const { ongoto } = show();
    await fireEvent.click(
      screen.getByRole("button", { name: /Strike on Goblin/ }),
    );
    await fireEvent.click(screen.getByRole("button", { name: /Start/ }));
    expect(ongoto.mock.calls).toEqual([[1], [0]]);
  });

  it("marks the group the battle stands at", () => {
    show({ cursor: 2 });
    expect(
      screen
        .getByRole("button", { name: /Ends the turn/ })
        .getAttribute("aria-current"),
    ).toBe("step");
    expect(
      screen
        .getByRole("button", { name: /Strike on Goblin/ })
        .getAttribute("aria-current"),
    ).toBeNull();
  });

  it("shows what a reaction does under the event that set it off", async () => {
    show();
    const knockedOut = screen.getByText("Goblin is knocked out").closest("li")!;
    expect(within(knockedOut).getByText("Knight is healed")).toBeTruthy();
  });

  it("hides the log-only events until asked", async () => {
    show();
    expect(screen.queryByText("Last Words fires")).toBeNull();
    await fireEvent.click(
      screen.getByRole("checkbox", { name: "Show log-only events" }),
    );
    const knockedOut = screen.getByText("Goblin is knocked out").closest("li")!;
    expect(within(knockedOut).getByText("Last Words fires")).toBeTruthy();
  });

  it("shows only the events of the unit chosen, or of the kind chosen", async () => {
    show();
    await fireEvent.change(screen.getByLabelText("Unit"), {
      target: { value: "knight" },
    });
    expect(screen.getByText("Knight is healed")).toBeTruthy();
    expect(screen.getByText("Goblin hits")).toBeTruthy();
    await fireEvent.change(screen.getByLabelText("Unit"), {
      target: { value: "" },
    });
    await fireEvent.change(screen.getByLabelText("Event kind"), {
      target: { value: "heal" },
    });
    expect(screen.getByText("Knight is healed")).toBeTruthy();
    expect(screen.queryByText("Goblin hits")).toBeNull();
  });

  it("shows the data of an event, and selects its unit, when it is clicked", async () => {
    const { onunit } = show();
    expect(screen.queryByText("amount")).toBeNull();
    await fireEvent.click(
      screen.getByRole("button", { name: /Knight is healed/ }),
    );
    expect(screen.getByText("amount")).toBeTruthy();
    expect(onunit).toHaveBeenCalledWith("knight");
    await fireEvent.click(
      screen.getByRole("button", { name: /Knight is healed/ }),
    );
    expect(screen.queryByText("amount")).toBeNull();
  });
});
