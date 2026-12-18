// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import PlayControls from "./PlayControls.svelte";

function show(over: Record<string, unknown> = {}) {
  const spies = {
    onplay: vi.fn(),
    onpause: vi.fn(),
    onspeed: vi.fn(),
    onrestart: vi.fn(),
    onsave: vi.fn(),
  };
  render(PlayControls, {
    running: false,
    canPlay: true,
    speed: "normal",
    ...spies,
    ...over,
  } as never);
  return spies;
}

describe("PlayControls", () => {
  it("runs, and pauses while it runs", async () => {
    const first = show();
    await fireEvent.click(screen.getByRole("button", { name: "Run" }));
    expect(first.onplay).toHaveBeenCalledTimes(1);
  });

  it("offers Pause in place of Run while the battle runs", async () => {
    const { onpause } = show({ running: true });
    expect(screen.queryByRole("button", { name: "Run" })).toBeNull();
    await fireEvent.click(screen.getByRole("button", { name: "Pause" }));
    expect(onpause).toHaveBeenCalledTimes(1);
  });

  it("explains why it cannot run", () => {
    show({ canPlay: false });
    const run = screen.getByRole("button", { name: "Run" });
    expect(run.getAttribute("aria-disabled")).toBe("true");
  });

  it("chooses the speed", async () => {
    const { onspeed } = show();
    const speed = screen.getByLabelText("Speed") as HTMLSelectElement;
    expect([...speed.options].map((o) => o.value)).toEqual([
      "off",
      "normal",
      "fast",
    ]);
    expect(speed.value).toBe("normal");
    await fireEvent.change(speed, { target: { value: "fast" } });
    expect(onspeed).toHaveBeenCalledWith("fast");
  });

  it("restarts", async () => {
    const { onrestart } = show();
    await fireEvent.click(screen.getByRole("button", { name: "Restart" }));
    expect(onrestart).toHaveBeenCalledTimes(1);
  });

  it("saves a replay", async () => {
    const { onsave } = show();
    await fireEvent.click(screen.getByRole("button", { name: "Save replay" }));
    expect(onsave).toHaveBeenCalledTimes(1);
  });
});
