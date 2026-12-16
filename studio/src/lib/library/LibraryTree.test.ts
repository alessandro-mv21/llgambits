// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import type { Kind } from "../kinds";
import type { LibraryEntry } from "../state/project.svelte";
import LibraryTree from "./LibraryTree.svelte";

function entry(
  kind: Kind,
  id: string,
  extra: Partial<LibraryEntry> = {},
): LibraryEntry {
  return {
    kind,
    id,
    path: `content/${kind}/${id}.json`,
    name: null,
    problems: 0,
    playable: null,
    unplayable_reason: null,
    ...extra,
  };
}

const entries = [
  entry("skills", "fireball", { name: "Fireball", problems: 2 }),
  entry("skills", "attack", { name: "Attack" }),
  entry("statuses", "burn", { name: "Burn" }),
  entry("scenarios", "duel", {
    name: "Duel",
    playable: false,
    unplayable_reason: "content/skills/fireball.json: bad",
  }),
];

function setup() {
  const onselect = vi.fn();
  const onopen = vi.fn();
  render(LibraryTree, {
    entries,
    error: null,
    onretry: vi.fn(),
    selected: null,
    onselect,
    onopen,
  });
  return {
    onselect,
    onopen,
    tree: screen.getByRole("tree", { name: "Library" }),
  };
}

const kindItem = (name: RegExp) => screen.getByRole("treeitem", { name });

describe("LibraryTree", () => {
  it("shows the eight kinds with their counts", () => {
    setup();
    expect(kindItem(/^Elements, 0$/)).toBeTruthy();
    expect(kindItem(/^Skills, 2$/).getAttribute("aria-expanded")).toBe("true");
    // A kind with nothing in it has nothing to expand.
    expect(kindItem(/^Elements, 0$/).hasAttribute("aria-expanded")).toBe(false);
    expect(screen.getAllByRole("group")).toHaveLength(3);
  });

  it("has a single tab stop, the first item", () => {
    setup();
    const stops = screen
      .getAllByRole("treeitem")
      .filter((item) => item.getAttribute("tabindex") === "0");
    expect(stops).toHaveLength(1);
    expect(stops[0].getAttribute("aria-label")).toBe("Elements, 0");
  });

  it("walks with the arrows, folds and unfolds, and opens with Enter", async () => {
    const { onopen, onselect } = setup();
    kindItem(/^Elements/).focus();
    const press = (key: string) =>
      fireEvent.keyDown(document.activeElement!, { key });

    await press("End");
    await waitFor(() =>
      expect(document.activeElement?.getAttribute("aria-label")).toBe("Duel"),
    );
    await press("ArrowLeft"); // from a definition to its kind
    await waitFor(() =>
      expect(document.activeElement?.getAttribute("aria-label")).toBe(
        "Scenarios, 1",
      ),
    );
    await press("ArrowLeft"); // folds it
    expect(kindItem(/^Scenarios/).getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByRole("treeitem", { name: "Duel" })).toBeNull();
    await press("ArrowRight"); // unfolds it
    expect(kindItem(/^Scenarios/).getAttribute("aria-expanded")).toBe("true");
    await press("ArrowRight"); // into the group
    await waitFor(() =>
      expect(document.activeElement?.getAttribute("aria-label")).toBe("Duel"),
    );
    await press("Enter");
    expect(onselect).toHaveBeenCalledWith(
      expect.objectContaining({ id: "duel" }),
    );
    expect(onopen).toHaveBeenCalledWith(
      expect.objectContaining({ id: "duel" }),
    );

    await press("Home");
    await waitFor(() =>
      expect(document.activeElement?.getAttribute("aria-label")).toBe(
        "Elements, 0",
      ),
    );
    await press("ArrowDown");
    await waitFor(() =>
      expect(document.activeElement?.getAttribute("aria-label")).toBe(
        "Resources, 0",
      ),
    );
  });

  it("selects on click and opens on double click", async () => {
    const { onselect, onopen } = setup();
    const item = screen.getByRole("treeitem", { name: "Burn" });
    await fireEvent.click(item);
    expect(onselect).toHaveBeenCalledWith(
      expect.objectContaining({ id: "burn" }),
    );
    expect(onopen).not.toHaveBeenCalled();
    await fireEvent.dblClick(item);
    expect(onopen).toHaveBeenCalledWith(
      expect.objectContaining({ id: "burn" }),
    );
  });

  it("describes problems and unplayable scenarios", () => {
    setup();
    const fireball = screen.getByRole("treeitem", { name: "Fireball" });
    expect(fireball.getAttribute("aria-describedby")).toBeTruthy();
    expect(
      document.getElementById(fireball.getAttribute("aria-describedby")!)
        ?.textContent,
    ).toBe("2 problems");
    const duel = screen.getByRole("treeitem", { name: "Duel" });
    expect(
      document.getElementById(duel.getAttribute("aria-describedby")!)
        ?.textContent,
    ).toBe("Unplayable: content/skills/fireball.json: bad");
  });

  it("filters by the search text and by problems", async () => {
    setup();
    await fireEvent.input(screen.getByLabelText("Search"), {
      target: { value: "bur" },
    });
    expect(
      screen.getAllByRole("treeitem", { name: /^(?!.*, \d)/ }),
    ).toHaveLength(1);
    expect(kindItem(/^Statuses, 1$/)).toBeTruthy();
    expect(kindItem(/^Skills, 0$/)).toBeTruthy();
    await fireEvent.input(screen.getByLabelText("Search"), {
      target: { value: "" },
    });
    await fireEvent.click(screen.getByLabelText("With problems"));
    expect(screen.getByRole("treeitem", { name: "Fireball" })).toBeTruthy();
    expect(screen.queryByRole("treeitem", { name: "Attack" })).toBeNull();
  });

  it("says when nothing matches", async () => {
    setup();
    await fireEvent.input(screen.getByLabelText("Search"), {
      target: { value: "zzz" },
    });
    expect(screen.getByText("Nothing matches.")).toBeTruthy();
  });
});
