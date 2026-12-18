// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import FacingPicker from "./FacingPicker.svelte";

const facings = ["right", "up", "down", "left"] as const;

describe("FacingPicker", () => {
  it("offers each facing, the current one first and focused", () => {
    render(FacingPicker, { facings: [...facings], onpick: vi.fn() });
    const buttons = screen.getAllByRole("button");
    expect(buttons.map((button) => button.textContent?.trim())).toEqual([
      "Right (current)",
      "Up",
      "Down",
      "Left",
    ]);
    expect(document.activeElement).toBe(buttons[0]);
  });

  it("keeps the current facing on Enter, and turns on a click or an arrow", async () => {
    const onpick = vi.fn();
    render(FacingPicker, { facings: [...facings], onpick });
    await fireEvent.click(document.activeElement as HTMLElement);
    await fireEvent.click(screen.getByRole("button", { name: "Down" }));
    await fireEvent.keyDown(window, { key: "ArrowLeft" });
    expect(onpick.mock.calls).toEqual([["right"], ["down"], ["left"]]);
  });

  it("ignores an arrow for a facing it does not offer", async () => {
    const onpick = vi.fn();
    render(FacingPicker, { facings: ["right", "up"], onpick });
    await fireEvent.keyDown(window, { key: "ArrowDown" });
    expect(onpick).not.toHaveBeenCalled();
  });

  it("leaves the arrows alone in a dialog, a field and where they were taken", async () => {
    const onpick = vi.fn();
    render(FacingPicker, { facings: [...facings], onpick });

    const field = document.createElement("select");
    document.body.append(field);
    await fireEvent.keyDown(field, { key: "ArrowLeft" });
    field.remove();

    const taken = new KeyboardEvent("keydown", {
      key: "ArrowLeft",
      cancelable: true,
    });
    taken.preventDefault();
    window.dispatchEvent(taken);

    const dialog = document.createElement("dialog");
    dialog.setAttribute("open", "");
    document.body.append(dialog);
    await fireEvent.keyDown(window, { key: "ArrowLeft" });
    dialog.remove();

    expect(onpick).not.toHaveBeenCalled();
  });
});
