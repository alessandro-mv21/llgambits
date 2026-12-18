import { describe, expect, it } from "vitest";
import guide from "../../../../docs/studio/playing.md?raw";
import { SHORTCUT_GROUPS } from "./shortcuts";

describe("SHORTCUT_GROUPS", () => {
  it("tells each shortcut of a group apart, which is how the overlay keys its rows", () => {
    for (const group of SHORTCUT_GROUPS) {
      const does = group.shortcuts.map((shortcut) => shortcut.does);
      expect(new Set(does).size).toBe(does.length);
    }
  });

  it("agree with the table of shortcuts of the play guide", () => {
    for (const title of ["Everywhere", "Playing a battle"]) {
      const group = SHORTCUT_GROUPS.find(
        (candidate) => candidate.title === title,
      );
      for (const { keys, does } of group?.shortcuts ?? []) {
        const cell = keys.map((key) => `\`${key}\``).join(" or ");
        expect(guide).toContain(`| ${cell} | ${does} |`);
      }
    }
  });
});
