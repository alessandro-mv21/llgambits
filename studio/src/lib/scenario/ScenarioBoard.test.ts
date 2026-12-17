// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Cell } from "../board/geometry";
import Editor from "../editor/Editor.svelte";
import { EditorState, type Doc } from "../editor/editor.svelte";
import EditorProperties from "../editor/EditorProperties.svelte";
import { project } from "../state/project.svelte";
import { removeBoard } from "./edit";
import { library, serve, skirmish } from "./scenario.fixture";

const get = vi.hoisted(() => vi.fn());
const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: put },
}));

// jsdom lacks what the board and the dialog use.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

// jsdom has no layout: cells are 24 px and the board starts at the top left.
const CELL = 24;
const middle = ([x, y]: Cell) => ({
  clientX: x * CELL + CELL / 2,
  clientY: y * CELL + CELL / 2,
});

let server: ReturnType<typeof serve>;
let editors: EditorState[] = [];

async function open(data: Doc = skirmish, named = true) {
  server = serve(get, put, data);
  const editor = new EditorState(
    { kind: "scenarios", id: "skirmish" },
    { delay: 20 },
  );
  editors.push(editor);
  await waitFor(() => expect(editor.phase).toBe("ready"));
  render(Editor, { editor, onopen: vi.fn() });
  render(EditorProperties, { editor });
  // The names come from the server's view of the units.
  if (named) {
    await waitFor(() =>
      expect(document.body.innerHTML).toContain("Iron Knight"),
    );
  }
  return editor;
}

const grid = () => screen.getByRole("grid", { name: "Board" });
const cell = (name: RegExp | string) => screen.getByRole("gridcell", { name });
const tool = (name: string) => screen.getByRole("button", { name });
const tray = () => screen.getByRole("region", { name: "Not on the board" });
const boardOf = (editor: EditorState) =>
  editor.data?.board as Record<string, unknown>;
const unitOf = (editor: EditorState, index: number) =>
  (editor.data?.units as Doc[])[index];

/** A press, a drag across cells and a release, as the pointer does it. */
async function drag(cells: Cell[]) {
  await fireEvent.pointerDown(grid(), middle(cells[0]));
  for (const next of cells.slice(1)) {
    await fireEvent.pointerMove(grid(), { ...middle(next), buttons: 1 });
  }
  await fireEvent.pointerUp(grid(), middle(cells[cells.length - 1]));
}

const key = (name: string, init: KeyboardEventInit = {}) =>
  fireEvent.keyDown(grid(), { key: name, ...init });
const undo = () => key("z", { ctrlKey: true });

/** Moves the keyboard cursor to a cell: the first arrow lands on the first cell. */
async function goTo([x, y]: Cell) {
  await key("ArrowRight");
  for (let i = 0; i < x; i++) await key("ArrowRight");
  for (let i = 0; i < y; i++) await key("ArrowDown");
}

beforeEach(() => {
  project.close();
  project.summary = {
    name: "P",
    path: "/p",
    revision: 1,
    seed: 1,
    team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
    counts: {},
    problems: 0,
  };
  project.library = library;
});

afterEach(async () => {
  cleanup();
  await Promise.all(editors.map((editor) => editor.dispose()));
  editors = [];
});

describe("the board of a scenario", () => {
  it("draws the units where the scenario puts them, with the names the server gives", async () => {
    await open();
    expect(cell("0, 1, unit Iron Knight, player")).toBeTruthy();
    expect(cell("5, 1, unit Goblin, opponent")).toBeTruthy();
    expect(cell("1, 0, obstacle")).toBeTruthy();
    expect(cell("4, 3, zone fire")).toBeTruthy();
    expect(
      within(tray()).getByRole("button", { name: "Ash Archer" }),
    ).toBeTruthy();
  });

  it("a_unit_without_a_model_is_drawn", async () => {
    await open();
    expect(cell("5, 0, unit Rogue, opponent")).toBeTruthy();
    // Its look is made of its own name: the initials of "Rogue", two letters.
    expect(screen.getAllByText("RO")).toHaveLength(1);
    expect(
      screen.getByRole("img", { name: "Rogue, opponent", hidden: true }),
    ).toBeTruthy();
  });

  it("highlights the unit whose entry is selected in the list", async () => {
    const editor = await open();
    editor.select("units[2]");
    await waitFor(() => {
      const mark = document.querySelector('[data-kind="selection"]');
      expect(mark?.getAttribute("x")).toBe(String(5 * CELL + 1.5));
    });
  });

  it("selects the entry of a unit that is clicked, and Properties shows its form", async () => {
    const editor = await open();
    await fireEvent.pointerDown(grid(), middle([5, 1]));
    await fireEvent.pointerUp(grid(), middle([5, 1]));
    expect(editor.selected).toBe("units[2]");
    expect(screen.getByRole("heading", { name: "Unit 3" })).toBeTruthy();
  });
});

describe("painting", () => {
  it("a stroke over four cells is one undo step", async () => {
    const editor = await open();
    await fireEvent.click(tool("Elevation"));
    await key("3");
    await drag([
      [0, 2],
      [1, 2],
      [2, 2],
      [3, 2],
    ]);
    expect(boardOf(editor).elevation).toEqual([
      [0, 0, 0, 0, 0, 0],
      [0, 0, 0, 0, 0, 0],
      [3, 3, 3, 3, 0, 0],
      [0, 0, 0, 0, 0, 0],
    ]);
    await undo();
    expect(boardOf(editor)).not.toHaveProperty("elevation");
    expect(editor.canUndo).toBe(false);
  });

  it("the first cell of an obstacle stroke decides, so dragging never flickers", async () => {
    const editor = await open();
    await fireEvent.click(tool("Obstacle"));
    // It starts on an obstacle: it takes obstacles off and leaves free cells alone.
    await drag([
      [1, 0],
      [2, 0],
      [3, 0],
      [4, 0],
    ]);
    expect(boardOf(editor).obstacles).toEqual([[5, 3]]);
    // It starts on a free cell: it puts obstacles on, over the ones there too.
    await drag([
      [4, 0],
      [3, 0],
      [2, 0],
    ]);
    expect(boardOf(editor).obstacles).toEqual([
      [5, 3],
      [4, 0],
      [3, 0],
      [2, 0],
    ]);
    await undo();
    expect(boardOf(editor).obstacles).toEqual([[5, 3]]);
  });

  it("places the chosen zone with the turns it lasts, and takes it off the same way", async () => {
    const editor = await open();
    await fireEvent.click(tool("Zone"));
    await fireEvent.change(screen.getByLabelText("Turns"), {
      target: { value: "2" },
    });
    await drag([
      [0, 3],
      [1, 3],
    ]);
    expect(boardOf(editor).zones).toEqual([
      { zone: "fire", cell: [4, 3], turns: null },
      { zone: "fire", cell: [0, 3], turns: 2 },
      { zone: "fire", cell: [1, 3], turns: 2 },
    ]);
    // It starts on a zone: it takes zones off, and leaves the empty cell alone.
    await drag([
      [4, 3],
      [3, 3],
      [2, 3],
      [1, 3],
    ]);
    expect(boardOf(editor).zones).toEqual([
      { zone: "fire", cell: [0, 3], turns: 2 },
    ]);
  });

  it("paints with the keyboard: a key held is one stroke until it is let go", async () => {
    const editor = await open();
    await fireEvent.click(tool("Obstacle"));
    await goTo([0, 3]);
    await key("Enter");
    await key("Enter", { repeat: true });
    await key("ArrowRight");
    await key("ArrowRight");
    await fireEvent.keyUp(grid(), { key: "Enter" });
    expect(boardOf(editor).obstacles).toEqual([
      [1, 0],
      [2, 0],
      [5, 3],
      [0, 3],
      [1, 3],
      [2, 3],
    ]);
    await undo();
    expect(boardOf(editor).obstacles).toEqual([
      [1, 0],
      [2, 0],
      [5, 3],
    ]);
  });

  it("keeps the strokes of a board that was shown again as steps of their own", async () => {
    const editor = await open();
    await fireEvent.click(tool("Obstacle"));
    await drag([[3, 3]]);
    cleanup();
    render(Editor, { editor, onopen: vi.fn() });
    await fireEvent.click(tool("Obstacle"));
    await drag([[4, 3]]);
    expect(boardOf(editor).obstacles).toContainEqual([4, 3]);
    editor.undo();
    expect(boardOf(editor).obstacles).toContainEqual([3, 3]);
    editor.undo();
    expect(boardOf(editor).obstacles).not.toContainEqual([3, 3]);
  });

  it("keeps its keys for the fields: typing in one does not use them", async () => {
    const editor = await open();
    editor.select("units[0]");
    await fireEvent.click(tool("Obstacle"));
    const width = screen.getByLabelText("Width");
    await fireEvent.keyDown(width, { key: "Escape" });
    await fireEvent.keyDown(width, { key: "t" });
    await fireEvent.keyDown(width, { key: "5" });
    expect(tool("Obstacle").getAttribute("aria-pressed")).toBe("true");
    expect(unitOf(editor, 0).team).toBe("player");
  });

  it("ends a stroke made with the keyboard when focus leaves the board", async () => {
    const editor = await open();
    await fireEvent.click(tool("Obstacle"));
    await goTo([0, 3]);
    await key("Enter");
    await fireEvent.focusOut(grid());
    await key("ArrowRight");
    expect(boardOf(editor).obstacles).toContainEqual([0, 3]);
    expect(boardOf(editor).obstacles).not.toContainEqual([1, 3]);
  });

  it("goes back to Select with Escape", async () => {
    await open();
    await fireEvent.click(tool("Obstacle"));
    expect(tool("Obstacle").getAttribute("aria-pressed")).toBe("true");
    await key("Escape");
    expect(tool("Select").getAttribute("aria-pressed")).toBe("true");
  });
});

describe("units", () => {
  it("saves the cell a unit is dragged to, and selects it", async () => {
    const editor = await open();
    await drag([
      [0, 1],
      [2, 1],
      [3, 2],
    ]);
    expect(unitOf(editor, 0).position).toEqual([3, 2]);
    expect(editor.selected).toBe("units[0]");
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect((server.saved[0].units as Doc[])[0].position).toEqual([3, 2]);
    await waitFor(() =>
      expect(cell("3, 2, unit Iron Knight, player")).toBeTruthy(),
    );
  });

  it("puts a unit of the tray on the cell the keyboard is on", async () => {
    const editor = await open();
    await fireEvent.click(
      within(tray()).getByRole("button", { name: "Ash Archer" }),
    );
    expect(screen.getByText(/^Placing Ash Archer/)).toBeTruthy();
    await goTo([3, 2]);
    await key("Enter");
    expect(unitOf(editor, 1).position).toEqual([3, 2]);
    expect(within(tray()).queryByRole("button")).toBeNull();
  });

  it("moves a unit with Enter on it and Enter on another cell, and Escape gives up", async () => {
    const editor = await open();
    await goTo([0, 1]);
    await key("Enter");
    await key("ArrowRight");
    await key("Escape");
    await key("Enter");
    expect(unitOf(editor, 0).position).toEqual([0, 1]);
    await key("ArrowLeft");
    await key("Enter");
    await key("ArrowRight");
    await key("Enter");
    expect(unitOf(editor, 0).position).toEqual([1, 1]);
    await undo();
    expect(unitOf(editor, 0).position).toEqual([0, 1]);
  });

  it("turns the selected unit with Shift and an arrow, and with the handle", async () => {
    const editor = await open();
    editor.select("units[0]");
    await key("ArrowLeft", { shiftKey: true });
    expect(unitOf(editor, 0).facing).toBe("left");
    await fireEvent.click(
      screen.getByRole("button", { name: /^Facing left, turn a quarter/ }),
    );
    expect(unitOf(editor, 0).facing).toBe("up");
    await fireEvent.click(
      screen.getByRole("button", { name: /^Facing up, turn a quarter/ }),
    );
    expect(unitOf(editor, 0).facing).toBe("right");
    await fireEvent.click(
      screen.getByRole("button", { name: /nearest enemy/ }),
    );
    expect(unitOf(editor, 0)).not.toHaveProperty("facing");
  });

  it("turns the selected unit with the handle on the board", async () => {
    const editor = await open();
    editor.select("units[0]");
    const handle = () =>
      document.querySelector<SVGElement>("[data-part='handle']");
    await waitFor(() => expect(handle()).not.toBeNull());
    await fireEvent.click(handle()!);
    expect(unitOf(editor, 0).facing).toBe("up");
    await fireEvent.click(handle()!);
    expect(unitOf(editor, 0).facing).toBe("right");
    // It is for the Select tool: painting does not draw it.
    await fireEvent.click(tool("Obstacle"));
    expect(handle()).toBeNull();
  });

  it("names the handle button as it reads, whatever the unit faces", async () => {
    const editor = await open();
    editor.select("units[0]");
    const button = await screen.findByRole("button", { name: /^Facing auto/ });
    expect(button.textContent).toContain("Facing auto");
  });

  it("makes every move, turn and team change a step of its own", async () => {
    const editor = await open();
    editor.select("units[0]");
    await key("t");
    await key("t");
    await key("ArrowLeft", { shiftKey: true });
    await key("ArrowUp", { shiftKey: true });
    expect(unitOf(editor, 0).team).toBe("player");
    editor.undo();
    expect(unitOf(editor, 0).facing).toBe("left");
    editor.undo();
    expect(unitOf(editor, 0)).not.toHaveProperty("facing");
    editor.undo();
    expect(unitOf(editor, 0).team).toBe("opponent");
    editor.undo();
    expect(unitOf(editor, 0).team).toBe("player");
  });

  it("does not switch the team again while T is held", async () => {
    const editor = await open();
    editor.select("units[0]");
    await key("t");
    await key("t", { repeat: true });
    expect(unitOf(editor, 0).team).toBe("opponent");
  });

  it("puts a picked-up unit down where Enter is pressed, on another unit too", async () => {
    const editor = await open();
    await fireEvent.click(
      within(tray()).getByRole("button", { name: "Ash Archer" }),
    );
    await goTo([0, 1]);
    await key("Enter", { repeat: true });
    expect(unitOf(editor, 1)).not.toHaveProperty("position");
    await key("Enter");
    expect(unitOf(editor, 1).position).toEqual([0, 1]);
    expect(unitOf(editor, 0).position).toEqual([0, 1]);
  });

  it("forgets a pick-up when the unit is no longer at its entry", async () => {
    const editor = await open();
    await fireEvent.click(
      within(tray()).getByRole("button", { name: "Ash Archer" }),
    );
    expect(screen.queryByText(/^Placing Ash Archer/)).not.toBeNull();
    editor.moveEntry("units", 1, 0);
    await waitFor(() =>
      expect(screen.queryByText(/^Placing Ash Archer/)).toBeNull(),
    );
  });

  it("says where the units of the reserve are", async () => {
    await open();
    expect(within(tray()).getByText(/Reserve list below/)).toBeTruthy();
  });

  it("switches the team of the selected unit with T", async () => {
    const editor = await open();
    editor.select("units[0]");
    await key("t");
    expect(unitOf(editor, 0).team).toBe("opponent");
    await key("T");
    expect(unitOf(editor, 0).team).toBe("player");
  });
});

describe("the size", () => {
  it("says what a smaller board drops, and one undo gives it back", async () => {
    const editor = await open();
    await fireEvent.change(screen.getByLabelText("Width"), {
      target: { value: "2" },
    });
    expect(boardOf(editor)).toMatchObject({
      width: 2,
      obstacles: [[1, 0]],
      zones: [],
    });
    expect(
      screen.getByText("Dropped 2 obstacles and 1 zone outside 2×4"),
    ).toBeTruthy();
    await undo();
    expect(boardOf(editor)).toEqual((skirmish as Doc).board);
    expect(screen.queryByText(/^Dropped/)).toBeNull();
    expect(editor.canUndo).toBe(false);
  });

  it("keeps the units a smaller board leaves outside, in the tray", async () => {
    const editor = await open();
    await fireEvent.change(screen.getByLabelText("Width"), {
      target: { value: "2" },
    });
    expect(unitOf(editor, 2).position).toEqual([5, 1]);
    const goblin = within(tray()).getByRole("button", { name: /Goblin/ });
    expect(goblin.textContent).toContain("outside the board");
  });

  it("refuses a size that is not a whole number of cells", async () => {
    const editor = await open();
    const width = screen.getByLabelText("Width") as HTMLInputElement;
    await fireEvent.change(width, { target: { value: "0" } });
    expect(width.value).toBe("6");
    expect(boardOf(editor).width).toBe(6);
  });
});

describe("data the JSON view can make wrong", () => {
  it("skips what is not a cell, and draws the rest", async () => {
    await open({
      ...skirmish,
      board: {
        width: 6,
        height: 4,
        obstacles: [[1, 0], "x", null, [2], [9.5, 1]],
        zones: [{ zone: "fire" }, { zone: "fire", cell: [4, 3], turns: null }],
        elevation: [["a", 2]],
      },
    });
    expect(cell(/^1, 0, .*obstacle$/)).toBeTruthy();
    expect(cell("4, 3, zone fire")).toBeTruthy();
    expect(screen.getAllByRole("gridcell", { name: /obstacle/ })).toHaveLength(
      1,
    );
  });

  it("says so, instead of drawing the board, when it has no size", async () => {
    await open({ ...skirmish, board: { height: 4 } }, false);
    expect(screen.queryByRole("grid")).toBeNull();
    expect(screen.getByText(/not a whole number of at least 1/)).toBeTruthy();
    // The switch is still there to take the board away.
    expect(screen.getByRole("switch", { name: "Board" })).toBeTruthy();
  });
});

describe("the board switch", () => {
  const switchOf = () => screen.getByRole("switch", { name: "Board" });

  it("asks before it takes the board off, then shows the units as cards, and undoes", async () => {
    const editor = await open();
    await fireEvent.click(switchOf());
    expect(
      screen.getByText(
        "Remove the board? The positions, elevation, obstacles and zones are dropped.",
      ),
    ).toBeTruthy();
    await fireEvent.click(
      screen.getByRole("button", { name: "Keep the board" }),
    );
    expect(boardOf(editor)).toBeTruthy();
    expect((switchOf() as HTMLInputElement).checked).toBe(true);

    await fireEvent.click(switchOf());
    await fireEvent.click(
      screen.getByRole("button", { name: "Remove the board" }),
    );
    expect(editor.data).not.toHaveProperty("board");
    expect(unitOf(editor, 0)).not.toHaveProperty("position");
    const player = screen.getByRole("region", { name: "Player" });
    expect(await within(player).findByText("Iron Knight")).toBeTruthy();
    expect(within(player).getByText("Ash Archer")).toBeTruthy();
    const opponent = screen.getByRole("region", { name: "Opponent" });
    expect(within(opponent).getByText("Rogue")).toBeTruthy();
    expect(screen.queryByRole("grid")).toBeNull();

    editor.undo();
    expect(boardOf(editor)).toEqual((skirmish as Doc).board);
    expect(unitOf(editor, 0).position).toEqual([0, 1]);
    await waitFor(() => expect(screen.getByRole("grid")).toBeTruthy());
  });

  it("turns on an 8 by 6 board with every unit in the tray", async () => {
    const editor = await open(removeBoard(skirmish));
    await fireEvent.click(switchOf());
    expect(boardOf(editor)).toEqual({ width: 8, height: 6 });
    await waitFor(() =>
      expect(within(tray()).getAllByRole("button")).toHaveLength(4),
    );
  });
});
