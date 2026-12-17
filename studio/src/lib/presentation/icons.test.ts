import { describe, expect, it } from "vitest";
import list from "../../../scripts/icons.list?raw";
import icons from "./icons.json";

const entries = list
  .split("\n")
  .map((line) => line.trim())
  .filter((line) => line !== "" && !line.startsWith("#"))
  .map((line) => {
    const [author, name] = line.split("/");
    return { author, name };
  });
const set: Record<string, { path: string; author: string }> = icons;

describe("the icon set", () => {
  it("has every icon of the list, credited to the author the list names", () => {
    expect(entries.length).toBeGreaterThan(0);
    for (const { author, name } of entries) {
      expect(set[name], `${author}/${name}`).toBeDefined();
      expect(set[name].author).toBe(author);
    }
  });

  it("has nothing that is not in the list", () => {
    expect(Object.keys(set).sort()).toEqual(entries.map((e) => e.name).sort());
  });

  it("is sorted by name", () => {
    const names = Object.keys(set);
    expect(names).toEqual([...names].sort());
  });

  it("holds only path data: commands, numbers, separators and signs", () => {
    for (const [name, { path }] of Object.entries(set)) {
      expect(path, name).toMatch(/^[MmLlHhVvCcSsQqTtAaZz0-9.,eE+\-\s]+$/);
      expect(path.startsWith("M0 0h512v512H0z"), name).toBe(false);
    }
  });
});
