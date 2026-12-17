// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import OperationNotice from "./OperationNotice.svelte";

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe("OperationNotice", () => {
  it("shows nothing without a message", () => {
    render(OperationNotice, { message: null, ondismiss: vi.fn() });
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("lets a confirmation go away on its own", () => {
    const ondismiss = vi.fn();
    render(OperationNotice, {
      message: { tone: "positive", text: "Renamed a to b." },
      ondismiss,
    });
    expect(screen.getByRole("status").textContent).toContain("Renamed a to b.");
    vi.advanceTimersByTime(8000);
    expect(ondismiss).toHaveBeenCalledOnce();
  });

  it("keeps an error, and what waits for an answer, until it is dismissed", async () => {
    const ondismiss = vi.fn();
    const run = vi.fn();
    const view = render(OperationNotice, {
      message: { tone: "danger", text: "It failed." },
      ondismiss,
    });
    vi.advanceTimersByTime(20000);
    expect(ondismiss).not.toHaveBeenCalled();
    await view.rerender({
      message: {
        tone: "info",
        text: "Moved it to the trash.",
        action: { label: "Undo", run },
      },
    });
    vi.advanceTimersByTime(20000);
    expect(ondismiss).not.toHaveBeenCalled();
    await fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(run).toHaveBeenCalledOnce();
    expect(ondismiss).toHaveBeenCalledOnce();
  });
});
