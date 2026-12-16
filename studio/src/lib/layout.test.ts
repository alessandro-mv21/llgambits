import { describe, expect, it } from "vitest";
import {
  clampLayout,
  DEFAULT_LAYOUT,
  loadLayout,
  saveLayout,
  type Layout,
} from "./layout";

function memoryStorage(initial: Record<string, string> = {}): Storage {
  const data = new Map(Object.entries(initial));
  return {
    get length() {
      return data.size;
    },
    clear: () => data.clear(),
    getItem: (key) => data.get(key) ?? null,
    key: (index) => [...data.keys()][index] ?? null,
    removeItem: (key) => void data.delete(key),
    setItem: (key, value) => void data.set(key, value),
  };
}

describe("defaults", () => {
  it("has the documented sizes, all open", () => {
    expect(DEFAULT_LAYOUT).toEqual({
      left: 260,
      right: 320,
      bottom: 220,
      leftOpen: true,
      rightOpen: true,
      bottomOpen: true,
    });
  });

  it("is left alone on a roomy screen", () => {
    expect(clampLayout(DEFAULT_LAYOUT, 1600, 900)).toEqual(DEFAULT_LAYOUT);
  });
});

describe("clampLayout", () => {
  it("limits a too-wide right panel to 40% of the width", () => {
    const wide: Layout = { ...DEFAULT_LAYOUT, right: 900 };
    expect(clampLayout(wide, 1280, 800).right).toBe(512);
  });

  it("limits side panels to at least 180", () => {
    const thin: Layout = { ...DEFAULT_LAYOUT, left: 20, right: 0 };
    const clamped = clampLayout(thin, 1280, 800);
    expect(clamped.left).toBe(180);
    expect(clamped.right).toBe(180);
  });

  it("keeps the bottom panel between 120 and half the height", () => {
    expect(
      clampLayout({ ...DEFAULT_LAYOUT, bottom: 10 }, 1280, 800).bottom,
    ).toBe(120);
    expect(
      clampLayout({ ...DEFAULT_LAYOUT, bottom: 700 }, 1280, 800).bottom,
    ).toBe(400);
  });

  it("keeps 360 px for the centre at 1024, shrinking the right panel first", () => {
    const crowded: Layout = { ...DEFAULT_LAYOUT, left: 400, right: 400 };
    const clamped = clampLayout(crowded, 1024, 768);
    expect(clamped.left).toBe(400);
    expect(clamped.right).toBeLessThan(400);
    expect(clamped.right).toBeGreaterThanOrEqual(180);
    expect(1024 - clamped.left - clamped.right).toBeGreaterThanOrEqual(360);
  });

  it("shrinks the left panel once the right one is at its minimum", () => {
    const crowded: Layout = { ...DEFAULT_LAYOUT, left: 400, right: 400 };
    const clamped = clampLayout(crowded, 860, 768);
    expect(clamped.right).toBe(180);
    expect(clamped.left).toBeLessThan(400);
    expect(clamped.left).toBeGreaterThanOrEqual(180);
  });

  it("does not count a closed panel against the centre", () => {
    const closed: Layout = {
      ...DEFAULT_LAYOUT,
      left: 300,
      right: 300,
      rightOpen: false,
    };
    const clamped = clampLayout(closed, 800, 768);
    expect(clamped.left).toBe(300);
    expect(clamped.rightOpen).toBe(false);
  });

  it("keeps the open flags", () => {
    const flags = { ...DEFAULT_LAYOUT, leftOpen: false, bottomOpen: false };
    const clamped = clampLayout(flags, 1280, 800);
    expect(clamped.leftOpen).toBe(false);
    expect(clamped.bottomOpen).toBe(false);
  });
});

describe("loadLayout and saveLayout", () => {
  it("round-trips a layout", () => {
    const storage = memoryStorage();
    const layout: Layout = { ...DEFAULT_LAYOUT, left: 300, rightOpen: false };
    saveLayout(storage, layout);
    expect(storage.getItem("studio.layout")).not.toBeNull();
    expect(loadLayout(storage)).toEqual(layout);
  });

  it("keeps a layout per scope", () => {
    const storage = memoryStorage();
    saveLayout(storage, { ...DEFAULT_LAYOUT, left: 300 }, "/a");
    saveLayout(storage, { ...DEFAULT_LAYOUT, left: 400 }, "/b");
    expect(loadLayout(storage, "/a").left).toBe(300);
    expect(loadLayout(storage, "/b").left).toBe(400);
    expect(loadLayout(storage, "/c")).toEqual(DEFAULT_LAYOUT);
  });

  it.each([
    ["not json", "{"],
    ["not an object", "42"],
    ["null", "null"],
    ["a missing field", JSON.stringify({ left: 200 })],
    ["a string size", JSON.stringify({ ...DEFAULT_LAYOUT, left: "wide" })],
    ["a non-finite size", '{"left":1e999,"right":1,"bottom":1}'],
    ["a non-boolean flag", JSON.stringify({ ...DEFAULT_LAYOUT, leftOpen: 1 })],
  ])("gives the default for %s", (_name, stored) => {
    const storage = memoryStorage({ "studio.layout": stored });
    expect(loadLayout(storage)).toEqual(DEFAULT_LAYOUT);
  });

  it("gives the default without storage and survives a failing one", () => {
    expect(loadLayout(null)).toEqual(DEFAULT_LAYOUT);
    const failing = {
      getItem: () => {
        throw new Error("denied");
      },
      setItem: () => {
        throw new Error("denied");
      },
    } as unknown as Storage;
    expect(loadLayout(failing)).toEqual(DEFAULT_LAYOUT);
    expect(() => saveLayout(failing, DEFAULT_LAYOUT)).not.toThrow();
    expect(() => saveLayout(null, DEFAULT_LAYOUT)).not.toThrow();
  });
});
