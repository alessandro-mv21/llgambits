// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import { legalCommands } from "./battle.fixture";
import CommandBar from "./CommandBar.svelte";

function show(
  props: Partial<Parameters<typeof render<typeof CommandBar>>[1]> = {},
) {
  const spies = { onchoose: vi.fn(), oncommand: vi.fn() };
  render(CommandBar, {
    commands: legalCommands(),
    unit: "knight",
    grid: true,
    choice: null,
    ...spies,
    ...props,
  } as never);
  return spies;
}

const press = (key: string, init: KeyboardEventInit = {}) =>
  fireEvent.keyDown(window, { key, ...init });

describe("CommandBar", () => {
  it("offers Move, each skill and End turn", () => {
    show();
    for (const name of [/^Move/, /^Strike/, /^Fireball/, /^End turn/]) {
      expect(screen.getByRole("button", { name })).toBeTruthy();
    }
  });

  it("tells what a usable skill does as its tooltip", () => {
    show();
    const strike = screen.getByRole("button", { name: /^Strike/ });
    expect(strike.getAttribute("title")).toBe(
      "Deals physical damage at 100% of attack to an enemy within 1 cell.",
    );
  });

  it("has no Move without a grid", () => {
    show({ grid: false });
    expect(screen.queryByRole("button", { name: /^Move/ })).toBeNull();
  });

  it("disables a skill that has a problem, with the reason as its tooltip", async () => {
    const { onchoose } = show();
    const fireball = screen.getByRole("button", { name: /^Fireball/ });
    expect(fireball.getAttribute("title")).toBe("Not enough AP");
    expect(fireball.getAttribute("aria-disabled")).toBe("true");
    await fireEvent.click(fireball);
    expect(onchoose).not.toHaveBeenCalled();
  });

  it("disables Move when there is nowhere to go", () => {
    show({ commands: legalCommands({ moves: [] }) });
    expect(
      screen
        .getByRole("button", { name: /^Move/ })
        .getAttribute("aria-disabled"),
    ).toBe("true");
  });

  it("chooses a command on a click", async () => {
    const { onchoose } = show();
    await fireEvent.click(screen.getByRole("button", { name: /^Move/ }));
    await fireEvent.click(screen.getByRole("button", { name: /^Strike/ }));
    expect(onchoose.mock.calls).toEqual([
      [{ kind: "move" }],
      [{ kind: "skill", skill: "strike" }],
    ]);
  });

  it("marks the chosen command as pressed", () => {
    show({ choice: { kind: "skill", skill: "strike" } });
    const pressed = (name: RegExp) =>
      screen.getByRole("button", { name }).getAttribute("aria-pressed");
    expect(pressed(/^Strike/)).toBe("true");
    expect(pressed(/^Move/)).toBe("false");
  });

  it("maps 1-9 to the skills in order, M to Move and E to End turn", async () => {
    const { onchoose } = show();
    await press("m");
    await press("1");
    await press("2");
    await press("3");
    await press("e");
    expect(onchoose.mock.calls).toEqual([
      [{ kind: "move" }],
      [{ kind: "skill", skill: "strike" }],
      [{ kind: "facing" }],
    ]);
  });

  it("ends the turn at once when there is a single facing to end it with", async () => {
    const { onchoose, oncommand } = show({
      commands: legalCommands({ end_turn: [null] }),
      grid: false,
    });
    await press("e");
    expect(onchoose).not.toHaveBeenCalled();
    expect(oncommand).toHaveBeenCalledWith({
      type: "end_turn",
      unit: "knight",
      facing: null,
    });
  });

  it("cancels the choice with Escape, and does nothing when there is none", async () => {
    const none = show();
    await press("Escape");
    expect(none.onchoose).not.toHaveBeenCalled();
    const some = show({ choice: { kind: "move" } });
    await press("Escape");
    expect(some.onchoose).toHaveBeenCalledWith(null);
  });

  it("ignores keys while the focus is in a text field, with a modifier, or a dialog is open", async () => {
    const { onchoose } = show();
    const field = document.createElement("input");
    document.body.append(field);
    field.focus();
    await fireEvent.keyDown(field, { key: "m" });
    field.remove();
    await press("m", { ctrlKey: true });
    const dialog = document.createElement("dialog");
    document.body.append(dialog);
    dialog.setAttribute("open", "");
    await press("m");
    dialog.remove();
    expect(onchoose).not.toHaveBeenCalled();
  });

  it("shows the facing picker only while the facing is chosen", () => {
    show();
    expect(screen.queryByRole("group", { name: "Facing" })).toBeNull();
  });

  it("turns the unit to the facing picked, and ends the turn", async () => {
    const { oncommand } = show({ choice: { kind: "facing" } });
    expect(screen.getByRole("group", { name: "Facing" })).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Up" }));
    expect(oncommand).toHaveBeenCalledWith({
      type: "end_turn",
      unit: "knight",
      facing: "up",
    });
  });

  it("uses a skill with nothing to aim with a button", async () => {
    const roar = {
      skill: "roar",
      name: "Roar",
      summary: "",
      description: "",
      problem: null,
      aims: [{ aim: null, target: null, area: [], recipients: [] }],
    };
    const { oncommand } = show({
      commands: legalCommands({ skills: [roar] }),
      choice: { kind: "skill", skill: "roar" },
    });
    await fireEvent.click(screen.getByRole("button", { name: "Use Roar" }));
    expect(oncommand).toHaveBeenCalledWith({
      type: "skill",
      unit: "knight",
      skill: "roar",
    });
  });
});
