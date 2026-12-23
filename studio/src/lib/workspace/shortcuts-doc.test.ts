import { describe, expect, it } from "vitest";
import page from "../../../../docs/studio/shortcuts.md?raw";
import { SHORTCUT_GROUPS } from "./shortcuts";

/** What the page says about one group: its title, where it works, its table rows. */
interface PageGroup {
  title: string;
  where: string | undefined;
  rows: { keys: string[]; does: string }[];
}

/**
 * Reads the page: one `##` section per group, a `Where:` line, a table of keys
 * and what they do. Every row of a table counts, whatever its first cell
 * holds, so that a row that is not written as a key in code is a difference.
 */
function readPage(text: string): PageGroup[] {
  return text
    .split(/^## /m)
    .slice(1)
    .map((section) => {
      const [title, ...lines] = section.split("\n");
      const where = lines
        .find((line) => line.startsWith("Where: "))
        ?.slice("Where: ".length)
        .replace(/\.$/, "");
      const rows = lines
        .filter((line) => line.startsWith("|"))
        .slice(2) // the header and the rule under it
        .map((line) => {
          const [, cell, does] = line.split(/^\| (.*?) \| (.*) \|$/);
          return {
            keys: cell.split(" or ").map((key) => key.replace(/^`|`$/g, "")),
            does,
          };
        });
      return { title, where, rows };
    });
}

describe("the shortcuts page", () => {
  const groups = readPage(page);

  it("has the groups of SHORTCUT_GROUPS, in the same order and no other", () => {
    expect(groups.map((group) => group.title)).toEqual(
      SHORTCUT_GROUPS.map((group) => group.title),
    );
  });

  it("lists in each group exactly its keys and what they do, and where they work", () => {
    for (const [i, group] of SHORTCUT_GROUPS.entries()) {
      expect(groups[i].rows, group.title).toEqual(
        group.shortcuts.map(({ keys, does }) => ({ keys, does })),
      );
      expect(groups[i].where, group.title).toBe(group.where);
    }
  });
});
