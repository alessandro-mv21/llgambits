// @vitest-environment jsdom
import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/svelte";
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
  const onnew = vi.fn();
  const onduplicate = vi.fn();
  const onrename = vi.fn();
  const ondelete = vi.fn();
  render(LibraryTree, {
    entries,
    error: null,
    onretry: vi.fn(),
    selected: null,
    onselect,
    onopen,
    onnew,
    onduplicate,
    onrename,
    ondelete,
  });
  return {
    onselect,
    onopen,
    onnew,
    onduplicate,
    onrename,
    ondelete,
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

  it("calls the units kind Unit models", () => {
    setup();
    expect(kindItem(/^Unit models, 0$/)).toBeTruthy();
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

  it("keeps the press of a double click from selecting the name, but not a single press", () => {
    setup();
    const item = screen.getByRole("treeitem", { name: "Burn" });
    const press = (detail: number) =>
      item.dispatchEvent(
        new MouseEvent("mousedown", {
          bubbles: true,
          cancelable: true,
          detail,
        }),
      );
    // dispatchEvent is false when the default action was prevented.
    expect(press(1)).toBe(true);
    expect(press(2)).toBe(false);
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

  describe("operations", () => {
    const burn = () => screen.getByRole("treeitem", { name: "Burn" });
    const item = (name: string | RegExp) =>
      screen.getByRole("menuitem", { name });

    it("has a New button for every kind, even an empty one", async () => {
      const { onnew } = setup();
      expect(screen.getAllByRole("button", { name: /^New / })).toHaveLength(8);
      await fireEvent.click(
        screen.getByRole("button", { name: "New element" }),
      );
      expect(onnew).toHaveBeenCalledWith("elements");
      // The click on the button is not a click on the kind: it stays unfolded.
      expect(kindItem(/^Skills, 2$/).getAttribute("aria-expanded")).toBe(
        "true",
      );
    });

    it("renames on F2 and deletes on Delete, for a definition only", async () => {
      const { onrename, ondelete } = setup();
      burn().focus();
      await fireEvent.keyDown(burn(), { key: "F2" });
      expect(onrename).toHaveBeenCalledWith(
        expect.objectContaining({ kind: "statuses", id: "burn" }),
      );
      await fireEvent.keyDown(burn(), { key: "Delete" });
      expect(ondelete).toHaveBeenCalledWith(
        expect.objectContaining({ kind: "statuses", id: "burn" }),
      );
      const kind = kindItem(/^Statuses/);
      await fireEvent.keyDown(kind, { key: "F2" });
      await fireEvent.keyDown(kind, { key: "Delete" });
      expect(onrename).toHaveBeenCalledOnce();
      expect(ondelete).toHaveBeenCalledOnce();
    });

    it("opens a menu with Shift+F10, walks it with the arrows, and Escape gives the focus back", async () => {
      const { onrename } = setup();
      burn().focus();
      await fireEvent.keyDown(burn(), { key: "F10", shiftKey: true });
      const menu = screen.getByRole("menu", { name: "Burn" });
      expect(
        within(menu)
          .getAllByRole("menuitem")
          .map((i) => i.textContent?.replace(/\s+/g, " ").trim()),
      ).toEqual(["Open", "Duplicate", "Rename F2", "Delete Delete"]);
      expect(document.activeElement).toBe(item("Open"));
      await fireEvent.keyDown(menu, { key: "ArrowDown" });
      expect(document.activeElement).toBe(item("Duplicate"));
      await fireEvent.keyDown(menu, { key: "ArrowUp" });
      await fireEvent.keyDown(menu, { key: "ArrowUp" }); // wraps
      expect(document.activeElement).toBe(item(/^Delete/));
      await fireEvent.keyDown(menu, { key: "Escape" });
      expect(screen.queryByRole("menu")).toBeNull();
      expect(document.activeElement).toBe(burn());

      await fireEvent.keyDown(burn(), { key: "ContextMenu" });
      await fireEvent.click(item(/^Rename/));
      expect(onrename).toHaveBeenCalledWith(
        expect.objectContaining({ id: "burn" }),
      );
      expect(screen.queryByRole("menu")).toBeNull();
      expect(document.activeElement).toBe(burn());
    });

    it("opens the same menu from its button and from a right click", async () => {
      const { onduplicate, onopen } = setup();
      await fireEvent.click(
        screen.getByRole("button", { name: "Actions for Burn" }),
      );
      await fireEvent.click(item("Duplicate"));
      expect(onduplicate).toHaveBeenCalledWith(
        expect.objectContaining({ id: "burn" }),
      );
      await fireEvent.contextMenu(burn());
      await fireEvent.click(item("Open"));
      expect(onopen).toHaveBeenCalledWith(
        expect.objectContaining({ id: "burn" }),
      );
    });

    it("closes the menu on a press elsewhere", async () => {
      setup();
      await fireEvent.contextMenu(burn());
      expect(screen.getByRole("menu")).toBeTruthy();
      await fireEvent.pointerDown(document.body);
      expect(screen.queryByRole("menu")).toBeNull();
    });

    it("offers New in the menu of a kind", async () => {
      const { onnew } = setup();
      const kind = kindItem(/^Statuses/);
      kind.focus();
      await fireEvent.keyDown(kind, { key: "ContextMenu" });
      await fireEvent.click(item("New status"));
      expect(onnew).toHaveBeenCalledWith("statuses");
    });

    it("leaves a key typed in one of its buttons to the button", async () => {
      const { onselect, onopen } = setup();
      const button = screen.getByRole("button", { name: "Actions for Burn" });
      button.focus();
      await fireEvent.keyDown(button, { key: "Enter" });
      expect(onselect).not.toHaveBeenCalled();
      expect(onopen).not.toHaveBeenCalled();
    });
  });
});
