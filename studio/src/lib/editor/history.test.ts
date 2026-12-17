// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { fieldOfChange, History, historyShortcut } from "./history";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("History", () => {
  it("undoes and redoes, and says when there is nothing to do", () => {
    const history = new History("a");
    expect(history.canUndo).toBe(false);
    expect(history.undo()).toBeNull();
    history.push("b");
    history.push("c");
    expect(history.canUndo).toBe(true);
    expect(history.undo()).toBe("b");
    expect(history.canRedo).toBe(true);
    expect(history.redo()).toBe("c");
    expect(history.redo()).toBeNull();
    expect(history.undo()).toBe("b");
    expect(history.undo()).toBe("a");
    expect(history.undo()).toBeNull();
    expect(history.canUndo).toBe(false);
  });

  it("merges pushes of the same group less than a second apart", () => {
    const history = new History("");
    history.push("h", "name");
    vi.advanceTimersByTime(900);
    history.push("he", "name");
    vi.advanceTimersByTime(900);
    history.push("hel", "name");
    expect(history.undo()).toBe("");
    expect(history.undo()).toBeNull();
  });

  it("starts a new step after a pause, or for another group", () => {
    const history = new History("");
    history.push("h", "name");
    vi.advanceTimersByTime(1001);
    history.push("he", "name");
    history.push("he!", "description");
    history.push("he!!", undefined);
    history.push("he!!!", undefined);
    expect(history.undo()).toBe("he!!");
    expect(history.undo()).toBe("he!");
    expect(history.undo()).toBe("he");
    expect(history.undo()).toBe("h");
    expect(history.undo()).toBe("");
  });

  it("merges a group held open however long it takes, until another push", () => {
    const history = new History("a");
    history.push("b", "stroke", Infinity);
    vi.advanceTimersByTime(60_000);
    history.push("c", "stroke", Infinity);
    history.push("d");
    expect(history.undo()).toBe("c");
    expect(history.undo()).toBe("a");
    expect(history.undo()).toBeNull();
  });

  it("starts a new step when the group held open changes", () => {
    const history = new History("a");
    history.push("b", "first", Infinity);
    history.push("c", "second", Infinity);
    history.push("d", "second", Infinity);
    expect(history.undo()).toBe("b");
    expect(history.undo()).toBe("a");
    expect(history.undo()).toBeNull();
  });

  it("does not merge a push that follows an undo into the step undone", () => {
    const history = new History("a");
    history.push("b", "name");
    expect(history.undo()).toBe("a");
    history.push("c", "name");
    expect(history.undo()).toBe("a");
  });

  it("keeps the last 200 steps", () => {
    const history = new History(0);
    for (let i = 1; i <= 250; i++) history.push(i);
    let undone = 0;
    while (history.undo() !== null) undone += 1;
    expect(undone).toBe(200);
  });

  it("drops the redo branch when something is pushed after an undo", () => {
    const history = new History("a");
    history.push("b");
    history.push("c");
    history.undo();
    history.push("d");
    expect(history.canRedo).toBe(false);
    expect(history.redo()).toBeNull();
    expect(history.undo()).toBe("b");
  });
});

describe("fieldOfChange", () => {
  const before = {
    name: "Fireball",
    effects: [{ power: 3 }, { power: 5 }],
    area: { shape: "single" },
  };

  it("names the field whose text or number changed", () => {
    expect(fieldOfChange(before, { ...before, name: "Fireballs" })).toBe(
      "name",
    );
    expect(
      fieldOfChange(before, {
        ...before,
        effects: [before.effects[0], { power: 6 }],
      }),
    ).toBe("effects[1].power");
  });

  it("gives none for a change that is not one value replaced by another", () => {
    // A key added, an item added, two fields at once, nothing.
    expect(fieldOfChange(before, { ...before, description: "x" })).toBe(
      undefined,
    );
    expect(
      fieldOfChange(before, { ...before, effects: [...before.effects, {}] }),
    ).toBe(undefined);
    expect(
      fieldOfChange(before, { ...before, name: "x", area: { shape: "line" } }),
    ).toBe(undefined);
    expect(fieldOfChange(before, before)).toBe(undefined);
    expect(
      fieldOfChange(before, { ...before, area: { shape: { r: 1 } } }),
    ).toBe(undefined);
  });
});

describe("historyShortcut", () => {
  const press = (init: KeyboardEventInit) => new KeyboardEvent("keydown", init);

  it("reads Ctrl or Cmd with Z as undo, Shift added or Y as redo", () => {
    expect(historyShortcut(press({ key: "z", ctrlKey: true }))).toBe("undo");
    expect(historyShortcut(press({ key: "z", metaKey: true }))).toBe("undo");
    expect(
      historyShortcut(press({ key: "Z", ctrlKey: true, shiftKey: true })),
    ).toBe("redo");
    expect(historyShortcut(press({ key: "y", ctrlKey: true }))).toBe("redo");
  });

  it("ignores other keys, keys without Ctrl or Cmd, and Alt combinations", () => {
    expect(historyShortcut(press({ key: "z" }))).toBeNull();
    expect(historyShortcut(press({ key: "a", ctrlKey: true }))).toBeNull();
    expect(
      historyShortcut(press({ key: "z", ctrlKey: true, altKey: true })),
    ).toBeNull();
    expect(
      historyShortcut(press({ key: "y", ctrlKey: true, shiftKey: true })),
    ).toBeNull();
  });
});
