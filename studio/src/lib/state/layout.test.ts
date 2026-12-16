import { describe, expect, it } from "vitest";
import { DEFAULT_LAYOUT } from "../layout";
import { LayoutState } from "./layout.svelte";

function memoryStorage(): Storage {
  const data = new Map<string, string>();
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

describe("LayoutState", () => {
  it("starts from the defaults", () => {
    const layout = new LayoutState("/p", memoryStorage());
    layout.resize(1600, 900);
    expect(layout.shown).toEqual(DEFAULT_LAYOUT);
  });

  it("limits a size to what the window allows and opens the panel", () => {
    const layout = new LayoutState("/p", memoryStorage());
    layout.resize(1280, 800);
    layout.toggle("left");
    layout.setSize("left", 5000);
    expect(layout.shown.left).toBe(512);
    expect(layout.shown.leftOpen).toBe(true);
    layout.setSize("left", 10);
    expect(layout.shown.left).toBe(180);
  });

  it("remembers the wanted sizes while the window is narrow", () => {
    const layout = new LayoutState("/p", memoryStorage());
    layout.resize(1600, 900);
    layout.setSize("right", 480);
    layout.resize(1024, 768);
    expect(layout.shown.right).toBeLessThan(480);
    layout.resize(1600, 900);
    expect(layout.shown.right).toBe(480);
  });

  it("collapses and reopens at the same size, per project", () => {
    const storage = memoryStorage();
    const layout = new LayoutState("/a", storage);
    layout.resize(1600, 900);
    layout.setSize("bottom", 300);
    layout.toggle("bottom");
    expect(layout.shown.bottomOpen).toBe(false);

    const again = new LayoutState("/a", storage);
    again.resize(1600, 900);
    expect(again.shown.bottomOpen).toBe(false);
    again.open("bottom");
    expect(again.shown.bottom).toBe(300);

    expect(new LayoutState("/b", storage).wanted).toEqual(DEFAULT_LAYOUT);
  });
});
