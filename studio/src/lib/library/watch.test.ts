// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Poller } from "./watch";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("Poller", () => {
  it("checks every interval while the page is visible", async () => {
    const check = vi.fn(async () => {});
    const poller = new Poller({ interval: 2000, check, visible: () => true });
    poller.start();
    await vi.advanceTimersByTimeAsync(6000);
    expect(check).toHaveBeenCalledTimes(3);
    poller.stop();
    await vi.advanceTimersByTimeAsync(6000);
    expect(check).toHaveBeenCalledTimes(3);
  });

  it("does not check while the page is hidden", async () => {
    let visible = false;
    const check = vi.fn(async () => {});
    const poller = new Poller({
      interval: 2000,
      check,
      visible: () => visible,
    });
    poller.start();
    await vi.advanceTimersByTimeAsync(6000);
    expect(check).not.toHaveBeenCalled();
    visible = true;
    document.dispatchEvent(new Event("visibilitychange"));
    expect(check).toHaveBeenCalledTimes(1);
    poller.stop();
  });

  it("does not stack checks", async () => {
    let release = () => {};
    const check = vi.fn(
      () =>
        new Promise<void>((resolve) => {
          release = resolve;
        }),
    );
    const poller = new Poller({ interval: 2000, check, visible: () => true });
    poller.start();
    await vi.advanceTimersByTimeAsync(10000);
    expect(check).toHaveBeenCalledTimes(1);
    release();
    await vi.advanceTimersByTimeAsync(2000);
    expect(check).toHaveBeenCalledTimes(2);
    poller.stop();
  });

  it("keeps going after a check that throws", async () => {
    const check = vi
      .fn<() => Promise<void>>()
      .mockRejectedValueOnce(new Error("boom"))
      .mockResolvedValue();
    const poller = new Poller({ interval: 1000, check, visible: () => true });
    const log = vi.spyOn(console, "error").mockImplementation(() => {});
    poller.start();
    await vi.advanceTimersByTimeAsync(3000);
    expect(check).toHaveBeenCalledTimes(3);
    expect(log).toHaveBeenCalledTimes(1);
    poller.stop();
    log.mockRestore();
  });
});
