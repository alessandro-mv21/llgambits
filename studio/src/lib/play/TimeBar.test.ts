// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import TimeBar from "./TimeBar.svelte";

function show(over: Record<string, unknown> = {}) {
  const spies = { ongoto: vi.fn(), onstep: vi.fn(), onrun: vi.fn() };
  render(TimeBar, {
    cursor: 2,
    total: 4,
    canStep: true,
    ...spies,
    ...over,
  } as never);
  return spies;
}

const press = (
  key: string,
  init: KeyboardEventInit = {},
  target: Window | Element = window,
) => fireEvent.keyDown(target, { key, ...init });

describe("TimeBar", () => {
  it("has a mark for each command, and goes to the one clicked", async () => {
    const { ongoto } = show();
    const marks = screen.getAllByRole("button", { name: /^After command/ });
    expect(marks).toHaveLength(4);
    expect(marks[1].getAttribute("aria-current")).toBe("step");
    await fireEvent.click(marks[3]);
    expect(ongoto).toHaveBeenCalledWith(4);
  });

  it("goes to the start, back one, steps and runs", async () => {
    const { ongoto, onstep, onrun } = show();
    await fireEvent.click(
      screen.getByRole("button", { name: "Back to the start" }),
    );
    await fireEvent.click(
      screen.getByRole("button", { name: "Back one command" }),
    );
    await fireEvent.click(screen.getByRole("button", { name: "Step" }));
    await fireEvent.click(
      screen.getByRole("button", { name: "Run to the end" }),
    );
    expect(ongoto.mock.calls).toEqual([[0], [1]]);
    expect(onstep).toHaveBeenCalledTimes(1);
    expect(onrun).toHaveBeenCalledTimes(1);
  });

  it("goes back one on Z and on Backspace, but not at the start", async () => {
    const { ongoto } = show();
    await press("z");
    await press("Backspace");
    expect(ongoto.mock.calls).toEqual([[1], [1]]);
  });

  it("does not go back at the start", async () => {
    const { ongoto } = show({ cursor: 0 });
    await press("z");
    await press("Backspace");
    expect(ongoto).not.toHaveBeenCalled();
    expect(
      screen
        .getByRole("button", { name: "Back one command" })
        .hasAttribute("disabled"),
    ).toBe(true);
  });

  it("steps on Space, when there is something to carry out", async () => {
    const { onstep } = show();
    await press(" ");
    expect(onstep).toHaveBeenCalledTimes(1);
  });

  it("does not step when nothing can be carried out", async () => {
    const { onstep } = show({ canStep: false });
    await press(" ");
    expect(onstep).not.toHaveBeenCalled();
  });

  it("leaves the keys alone while the user types, in a dialog or with a modifier", async () => {
    const { ongoto, onstep } = show();
    const input = document.body.appendChild(document.createElement("input"));
    await press("z", {}, input);
    await press(" ", {}, input);
    await press("z", { ctrlKey: true });
    const dialog = document.body.appendChild(document.createElement("dialog"));
    dialog.setAttribute("open", "");
    await press("z");
    dialog.remove();
    input.remove();
    expect(ongoto).not.toHaveBeenCalled();
    expect(onstep).not.toHaveBeenCalled();
  });
});
