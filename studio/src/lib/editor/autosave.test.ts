// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Conflict, createAutosave, type SaveState } from "./autosave";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

/** A save the test settles by hand. */
function slowSave() {
  const calls: {
    value: string;
    force: boolean;
    keepalive: boolean;
    done: (error?: unknown) => void;
  }[] = [];
  const save = vi.fn(
    (value: string, options: { force: boolean; keepalive: boolean }) =>
      new Promise<void>((resolve, reject) => {
        calls.push({
          value,
          ...options,
          done: (error) => (error === undefined ? resolve() : reject(error)),
        });
      }),
  );
  return { save, calls };
}

describe("createAutosave", () => {
  it("saves once, with the latest value, after the delay", async () => {
    const save = vi.fn().mockResolvedValue(undefined);
    const states: SaveState[] = [];
    const autosave = createAutosave<string>({
      save,
      onstate: (state) => states.push(state),
    });
    autosave.change("a");
    await vi.advanceTimersByTimeAsync(300);
    autosave.change("ab");
    await vi.advanceTimersByTimeAsync(300);
    expect(save).not.toHaveBeenCalled();
    expect(autosave.state).toBe("pending");
    await vi.advanceTimersByTimeAsync(100);
    expect(save).toHaveBeenCalledOnce();
    expect(save).toHaveBeenCalledWith("ab", { force: false, keepalive: false });
    expect(autosave.state).toBe("saved");
    expect(states).toEqual(["pending", "saving", "saved"]);
    autosave.dispose();
  });

  it("never runs two saves at once, and the latest value wins", async () => {
    const { save, calls } = slowSave();
    const autosave = createAutosave<string>({ save, delay: 100 });
    autosave.change("a");
    await vi.advanceTimersByTimeAsync(100);
    expect(autosave.state).toBe("saving");
    autosave.change("b");
    autosave.change("c");
    await vi.advanceTimersByTimeAsync(500);
    // The timer fired while "a" was still being saved: it waits.
    expect(calls).toHaveLength(1);
    calls[0].done();
    await vi.advanceTimersByTimeAsync(0);
    expect(calls.map((c) => c.value)).toEqual(["a", "c"]);
    calls[1].done();
    await vi.advanceTimersByTimeAsync(0);
    expect(autosave.state).toBe("saved");
    expect(save).toHaveBeenCalledTimes(2);
    autosave.dispose();
  });

  it("flush saves at once, and does nothing when everything is saved", async () => {
    const save = vi.fn().mockResolvedValue(undefined);
    const autosave = createAutosave<string>({ save });
    await autosave.flush();
    expect(save).not.toHaveBeenCalled();
    autosave.change("a");
    await autosave.flush();
    expect(save).toHaveBeenCalledOnce();
    expect(autosave.state).toBe("saved");
    // The timer was cancelled.
    await vi.advanceTimersByTimeAsync(1000);
    expect(save).toHaveBeenCalledOnce();
    autosave.dispose();
  });

  it("shows the error, keeps the value, and tries again at the next change or flush", async () => {
    const save = vi
      .fn()
      .mockRejectedValueOnce(new Error("Disk full"))
      .mockRejectedValueOnce(new Error("Disk full"))
      .mockResolvedValue(undefined);
    const autosave = createAutosave<string>({ save });
    autosave.change("a");
    await vi.advanceTimersByTimeAsync(400);
    expect(autosave.state).toBe("error");
    expect((autosave.error as Error).message).toBe("Disk full");
    autosave.change("ab");
    expect(autosave.state).toBe("pending");
    await vi.advanceTimersByTimeAsync(400);
    expect(autosave.state).toBe("error");
    await autosave.flush();
    expect(save).toHaveBeenLastCalledWith("ab", {
      force: false,
      keepalive: false,
    });
    expect(autosave.state).toBe("saved");
    expect(autosave.error).toBeNull();
    autosave.dispose();
  });

  it("stops at a conflict until the user picks, and keeping saves with force", async () => {
    const save = vi
      .fn()
      .mockRejectedValueOnce(new Conflict("changed on disk"))
      .mockResolvedValue(undefined);
    const autosave = createAutosave<string>({ save });
    autosave.change("a");
    await vi.advanceTimersByTimeAsync(400);
    expect(autosave.state).toBe("conflict");
    autosave.change("ab");
    await vi.advanceTimersByTimeAsync(1000);
    await autosave.flush();
    expect(save).toHaveBeenCalledOnce();
    expect(autosave.state).toBe("conflict");
    await autosave.keepMine();
    expect(save).toHaveBeenLastCalledWith("ab", {
      force: true,
      keepalive: false,
    });
    expect(autosave.state).toBe("saved");
    autosave.change("abc");
    await autosave.flush();
    expect(save).toHaveBeenLastCalledWith("abc", {
      force: false,
      keepalive: false,
    });
    autosave.dispose();
  });

  it("goes to a conflict when told the file changed, and discard forgets the edits", async () => {
    const save = vi.fn().mockResolvedValue(undefined);
    const autosave = createAutosave<string>({ save });
    autosave.change("a");
    autosave.conflict();
    await vi.advanceTimersByTimeAsync(1000);
    expect(save).not.toHaveBeenCalled();
    expect(autosave.state).toBe("conflict");
    autosave.discard();
    expect(autosave.state).toBe("saved");
    await autosave.flush();
    expect(save).not.toHaveBeenCalled();
    autosave.dispose();
  });

  it("flushes when the page is hidden, and with keepalive when it is left", async () => {
    const save = vi.fn().mockResolvedValue(undefined);
    const autosave = createAutosave<string>({ save });
    autosave.change("a");
    Object.defineProperty(document, "visibilityState", {
      value: "hidden",
      configurable: true,
    });
    document.dispatchEvent(new Event("visibilitychange"));
    await vi.advanceTimersByTimeAsync(0);
    expect(save).toHaveBeenLastCalledWith("a", {
      force: false,
      keepalive: false,
    });
    autosave.change("ab");
    window.dispatchEvent(new Event("pagehide"));
    await vi.advanceTimersByTimeAsync(0);
    expect(save).toHaveBeenLastCalledWith("ab", {
      force: false,
      keepalive: true,
    });
    Object.defineProperty(document, "visibilityState", {
      value: "visible",
      configurable: true,
    });
    document.dispatchEvent(new Event("visibilitychange"));
    autosave.change("abc");
    document.dispatchEvent(new Event("visibilitychange"));
    await vi.advanceTimersByTimeAsync(0);
    expect(save).toHaveBeenCalledTimes(2);
    autosave.dispose();
  });

  it("dispose flushes what is pending and stops listening to the page", async () => {
    const save = vi.fn().mockResolvedValue(undefined);
    const autosave = createAutosave<string>({ save });
    autosave.change("a");
    await autosave.dispose();
    expect(save).toHaveBeenCalledOnce();
    autosave.change("b");
    window.dispatchEvent(new Event("pagehide"));
    await vi.advanceTimersByTimeAsync(0);
    expect(save).toHaveBeenCalledOnce();
  });
});
