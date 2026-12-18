// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import DialoguePanel from "./DialoguePanel.svelte";

const lines = [
  { speaker: "Elder", unit: null, text: "Run, while you can." },
  { speaker: null, unit: null, text: "The door shuts." },
];

function show(delay: number | null) {
  const ondismiss = vi.fn();
  render(DialoguePanel, { lines, delay, ondismiss });
  return ondismiss;
}

describe("DialoguePanel", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("shows who speaks and what", () => {
    show(null);
    expect(screen.getByText("Elder")).toBeTruthy();
    expect(screen.getByText("Run, while you can.")).toBeTruthy();
    expect(screen.getByText("The door shuts.")).toBeTruthy();
  });

  it("waits for a click or Enter when it has no delay", async () => {
    const ondismiss = show(null);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(ondismiss).not.toHaveBeenCalled();
    await fireEvent.click(
      screen.getByRole("button", { name: /Run, while you can/ }),
    );
    await fireEvent.keyDown(window, { key: "Enter" });
    expect(ondismiss).toHaveBeenCalledTimes(2);
  });

  it("goes away by itself after its delay", async () => {
    const ondismiss = show(2000);
    await vi.advanceTimersByTimeAsync(1999);
    expect(ondismiss).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    expect(ondismiss).toHaveBeenCalledTimes(1);
  });

  it("leaves Enter alone on a button or a field", async () => {
    const ondismiss = show(null);
    const button = document.body.appendChild(document.createElement("button"));
    await fireEvent.keyDown(button, { key: "Enter" });
    button.remove();
    expect(ondismiss).not.toHaveBeenCalled();
  });
});
