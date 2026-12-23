import { describe, expect, it } from "vitest";
import { SHORTCUT_GROUPS } from "./shortcuts";

describe("SHORTCUT_GROUPS", () => {
  it("tells each shortcut of a group apart, which is how the overlay keys its rows", () => {
    for (const group of SHORTCUT_GROUPS) {
      const does = group.shortcuts.map((shortcut) => shortcut.does);
      expect(new Set(does).size).toBe(does.length);
    }
  });
});
