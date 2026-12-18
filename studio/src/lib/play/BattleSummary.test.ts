// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import BattleSummary from "./BattleSummary.svelte";

describe("BattleSummary", () => {
  it("tells the result, why, the objectives that held and the turns", async () => {
    const onrestart = vi.fn();
    const onsave = vi.fn();
    const onchanges = vi.fn();
    render(BattleSummary, {
      outcome: {
        result: "victory",
        reason: "objective",
        turns: 12,
        objectives: ["rout"],
      },
      objectives: [
        { id: "rout", text: "Defeat every opponent", active: true },
        { id: "escape", text: "Reach the gate", active: true },
      ],
      onrestart,
      onsave,
      onchanges,
    });
    expect(screen.getByRole("heading", { name: "Victory" })).toBeTruthy();
    expect(screen.getByText(/An objective was reached/)).toBeTruthy();
    expect(screen.getByText(/12 turns/)).toBeTruthy();
    expect(
      screen.getByText("Defeat every opponent").closest("li")?.textContent,
    ).toMatch(/held/i);
    expect(
      screen.getByText("Reach the gate").closest("li")?.textContent,
    ).not.toMatch(/held/i);
    await fireEvent.click(
      screen.getByRole("button", { name: "Restart battle" }),
    );
    expect(onrestart).toHaveBeenCalledTimes(1);
    await fireEvent.click(screen.getByRole("button", { name: "Save replay" }));
    expect(onsave).toHaveBeenCalledTimes(1);
    await fireEvent.click(
      screen.getByRole("button", { name: "Replay with changes" }),
    );
    expect(onchanges).toHaveBeenCalledTimes(1);
  });

  it("says the turn limit was reached", () => {
    render(BattleSummary, {
      outcome: {
        result: "draw",
        reason: "turn_limit",
        turns: 100,
        objectives: [],
      },
      objectives: [],
      onrestart: vi.fn(),
      onsave: vi.fn(),
      onchanges: vi.fn(),
    });
    expect(screen.getByRole("heading", { name: "Draw" })).toBeTruthy();
    expect(screen.getByText(/turn limit/i)).toBeTruthy();
    expect(screen.queryByRole("list", { name: "Objectives" })).toBeNull();
  });
});
