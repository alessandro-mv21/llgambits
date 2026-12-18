// @vitest-environment jsdom
import { fireEvent, render, screen, within } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import type { BoardDef } from "../content/types";
import icons from "../presentation/icons.json";
import { defaultToken, type ResolvedZone } from "../presentation/look";
import Board from "./Board.svelte";
import type { Cell } from "./geometry";

// jsdom lacks what the board uses to measure its room.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

const icon = Object.keys(icons)[0];

// jsdom has no layout: the room is 0 by 0, so cells are 24 px and the
// board starts at the top left of the drawing.
const CELL = 24;

const board: BoardDef = {
  width: 4,
  height: 3,
  obstacles: [[1, 0]],
  elevation: [
    [0, 0, 0, 0],
    [0, 1, 2, 0],
    [0, 0, 0, 0],
  ],
  zones: [{ zone: "fire", cell: [3, 2], turns: null }],
};

const fire: ResolvedZone = { colour: "#b8321c", pattern: "hatch", icon };

const knight = {
  key: "knight",
  cell: [0, 2] as Cell,
  look: defaultToken({ id: "knight", name: "Iron Knight" }, 0),
  team: "player" as const,
  facing: "right" as const,
  label: "Iron Knight, player",
};

const base = {
  board,
  tokens: [knight],
  teamColours: { player: "#2f7fd0", opponent: "#d4552f" },
  zoneLooks: { fire },
  highlights: [],
  cursor: null,
};

/** The point at the middle of a cell, in client coordinates. */
const middle = ([x, y]: Cell) => ({
  clientX: x * CELL + CELL / 2,
  clientY: y * CELL + CELL / 2,
});

/** Whether a drawn rectangle starts inside a cell. */
function startsIn(part: Element | null, [x, y]: Cell): boolean {
  const [left, top] = [
    Number(part?.getAttribute("x")),
    Number(part?.getAttribute("y")),
  ];
  return (
    left >= x * CELL &&
    left < (x + 1) * CELL &&
    top >= y * CELL &&
    top < (y + 1) * CELL
  );
}

const grid = () => screen.getByRole("grid");
const cell = (name: RegExp | string) => screen.getByRole("gridcell", { name });

describe("Board cells", () => {
  it("is a grid of rows of gridcells, as many as the board has", () => {
    render(Board, base);
    expect(within(grid()).getAllByRole("row")).toHaveLength(3);
    expect(within(grid()).getAllByRole("gridcell")).toHaveLength(12);
  });

  it("names each cell in words: where it is and what is on it", () => {
    render(Board, base);
    expect(cell(/^0, 0$/)).toBeTruthy();
    expect(cell("2, 1, elevation 2")).toBeTruthy();
    expect(cell("1, 0, obstacle")).toBeTruthy();
    expect(cell("3, 2, zone fire")).toBeTruthy();
    expect(cell("0, 2, unit Iron Knight, player")).toBeTruthy();
  });

  it("lists every zone of a cell, and its elevation and obstacle too", () => {
    render(Board, {
      ...base,
      board: {
        ...board,
        obstacles: [[3, 2]],
        elevation: [[0], [0], [0, 0, 0, 3]],
        zones: [
          { zone: "fire", cell: [3, 2], turns: null },
          { zone: "mud", cell: [3, 2], turns: 2 },
        ],
      },
      zoneLooks: { fire, mud: { ...fire, pattern: "dots" } },
    });
    expect(
      cell("3, 2, elevation 3, obstacle, zone fire, zone mud"),
    ).toBeTruthy();
  });

  it("draws the elevation as a number and tints the high cells", () => {
    const { container } = render(Board, base);
    const numbers = [...container.querySelectorAll("[data-part='elevation']")];
    expect(numbers.map((n) => n.textContent?.trim())).toEqual(["1", "2"]);
    const tint = (name: string) =>
      Number(
        cell(name)
          .querySelector("[data-part='tint']")
          ?.getAttribute("fill-opacity"),
      );
    expect(tint("0, 0")).toBe(0);
    expect(tint("2, 1, elevation 2")).toBeGreaterThan(
      tint("1, 1, elevation 1"),
    );
    expect(tint("1, 1, elevation 1")).toBeGreaterThan(0);
  });

  it("draws the elevation numbers over the tokens, so that they stay readable", () => {
    const { container } = render(Board, {
      ...base,
      board: { ...board, elevation: [[0], [0], [3]] },
    });
    const number = container.querySelector("[data-part='elevation']")!;
    const token = container.querySelector("foreignObject")!;
    expect(
      token.compareDocumentPosition(number) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).not.toBe(0);
  });

  it("draws an obstacle solid, and nothing else is", () => {
    const { container } = render(Board, base);
    expect(container.querySelectorAll("[data-part='obstacle']")).toHaveLength(
      1,
    );
    expect(
      cell("1, 0, obstacle").querySelector("[data-part='obstacle']"),
    ).not.toBeNull();
  });

  it("copes with a board that has no obstacles, no elevation, no zones", () => {
    render(Board, { ...base, board: { width: 2, height: 2 }, tokens: [] });
    expect(within(grid()).getAllByRole("gridcell")).toHaveLength(4);
    expect(cell("1, 1")).toBeTruthy();
  });
});

describe("Board zones", () => {
  const zoneParts = (container: HTMLElement) => [
    ...container.querySelectorAll<SVGElement>("[data-part='zone']"),
  ];

  it("draws a zone in its colour, with its pattern and its icon", () => {
    const { container } = render(Board, base);
    const [zone] = zoneParts(container);
    expect(zone.getAttribute("data-zone")).toBe("fire");
    const fill = zone.querySelector("[data-part='zone-fill']");
    expect(fill?.getAttribute("fill")).toBe("#b8321c");
    const overlay = zone.querySelector("[data-part='zone-pattern']");
    const id = overlay?.getAttribute("fill")?.match(/url\(#(.+)\)/)?.[1] ?? "";
    expect(id).not.toBe("");
    const pattern = container.querySelector(`pattern#${CSS.escape(id)}`);
    expect(pattern?.querySelector("path")?.getAttribute("stroke")).toBe(
      "#b8321c",
    );
    expect(zone.querySelector("svg")).not.toBeNull();
  });

  it("draws each pattern as its own shapes, and none for a plain zone", () => {
    const shapes = (pattern: ResolvedZone["pattern"]) => {
      const { container, unmount } = render(Board, {
        ...base,
        zoneLooks: { fire: { ...fire, pattern, icon: null } },
      });
      const result = {
        pattern: container.querySelector("pattern")?.innerHTML ?? null,
        overlay: container.querySelector("[data-part='zone-pattern']"),
        icon: container.querySelector("[data-part='zone'] svg"),
      };
      unmount();
      return result;
    };
    const hatch = shapes("hatch");
    const dots = shapes("dots");
    const lines = shapes("grid");
    expect(hatch.pattern).toContain("path");
    expect(dots.pattern).toContain("circle");
    expect(lines.pattern).toContain("path");
    expect(new Set([hatch.pattern, dots.pattern, lines.pattern]).size).toBe(3);
    const plain = shapes("plain");
    expect(plain.pattern).toBeNull();
    expect(plain.overlay).toBeNull();
    expect(plain.icon).toBeNull();
  });

  it("gives the patterns of two boards different ids", () => {
    const first = render(Board, base);
    const second = render(Board, base);
    const id = (container: HTMLElement) =>
      container.querySelector("pattern")?.id ?? "";
    expect(id(first.container)).not.toBe("");
    expect(id(first.container)).not.toBe(id(second.container));
  });

  it("splits a cell between its zones, each in its own colour", () => {
    const { container } = render(Board, {
      ...base,
      board: {
        ...board,
        zones: [
          { zone: "fire", cell: [3, 2], turns: null },
          { zone: "mud", cell: [3, 2], turns: 2 },
        ],
      },
      zoneLooks: { fire, mud: { ...fire, colour: "#2f6a4a", pattern: "dots" } },
    });
    const parts = zoneParts(container);
    expect(parts.map((part) => part.getAttribute("data-zone"))).toEqual([
      "fire",
      "mud",
    ]);
    const x = (part: SVGElement) =>
      Number(part.querySelector("[data-part='zone-fill']")?.getAttribute("x"));
    const width = (part: SVGElement) =>
      Number(
        part.querySelector("[data-part='zone-fill']")?.getAttribute("width"),
      );
    expect(x(parts[1])).toBe(x(parts[0]) + width(parts[0]));
    expect(width(parts[0]) + width(parts[1])).toBe(CELL);
  });

  it("draws a zone without a look in a neutral colour, without failing", () => {
    const { container } = render(Board, { ...base, zoneLooks: {} });
    const fill = container.querySelector("[data-part='zone-fill']");
    expect(fill?.getAttribute("fill")).toBe("var(--ink-muted)");
    expect(cell("3, 2, zone fire")).toBeTruthy();
  });
});

describe("Board tokens and highlights", () => {
  it("names a unit in a tooltip when the pointer rests on it", () => {
    render(Board, base);
    const token = screen.getByRole("img", {
      name: "Iron Knight, player",
      hidden: true,
    });
    expect(token.closest("[title]")?.getAttribute("title")).toBe(
      "Iron Knight, player",
    );
  });

  it("draws a token centred on its cell, with its facing", () => {
    const { container } = render(Board, base);
    const token = screen.getByRole("img", {
      name: "Iron Knight, player",
      hidden: true,
    });
    const holder = token.closest("foreignObject")!;
    const [x, y, size] = ["x", "y", "width"].map((name) =>
      Number(holder.getAttribute(name)),
    );
    expect(size).toBeLessThan(CELL);
    expect(x + size / 2).toBeCloseTo(0 * CELL + CELL / 2);
    expect(y + size / 2).toBeCloseTo(2 * CELL + CELL / 2);
    expect(container.querySelector("[data-part='notch']")).not.toBeNull();
  });

  it("passes the state of a unit on to its token, and draws nothing of it otherwise", () => {
    const plain = render(Board, base);
    expect(plain.container.querySelector("[data-part='hp']")).toBeNull();
    expect(plain.container.querySelector("[data-part='pip']")).toBeNull();
    plain.unmount();
    const { container } = render(Board, {
      ...base,
      tokens: [
        {
          ...knight,
          hp: { value: 10, max: 20 },
          resources: [{ value: 1, max: 2 }],
          ko: true,
          active: true,
          charging: true,
        },
      ],
    });
    expect(container.querySelector("[data-part='hp']")).not.toBeNull();
    expect(container.querySelectorAll("[data-part='pip']")).toHaveLength(2);
    expect(container.querySelector("[data-part='active']")).not.toBeNull();
    expect(container.querySelector("[data-part='charge']")).not.toBeNull();
    expect(container.querySelector<HTMLElement>(".token")?.style.filter).toBe(
      "grayscale(1)",
    );
  });

  it("keeps the tokens out of the way of assistive technology: the cell names them", () => {
    render(Board, base);
    expect(
      screen.queryByRole("img", { name: "Iron Knight, player" }),
    ).toBeNull();
    expect(cell(/Iron Knight, player$/)).toBeTruthy();
  });

  it("lets a highlight list a cell twice", () => {
    const { container } = render(Board, {
      ...base,
      highlights: [
        {
          cells: [
            [0, 0],
            [0, 0],
          ] as Cell[],
          kind: "area",
        },
      ],
    });
    expect(container.querySelectorAll("[data-part='highlight']")).toHaveLength(
      2,
    );
  });

  it("draws a highlight over each of its cells, by kind", () => {
    const { container } = render(Board, {
      ...base,
      highlights: [
        {
          cells: [
            [0, 0],
            [1, 1],
          ] as Cell[],
          kind: "reach",
        },
        { cells: [[2, 2]] as Cell[], kind: "problem" },
      ],
    });
    const kinds = [
      ...container.querySelectorAll("[data-part='highlight']"),
    ].map((part) => part.getAttribute("data-kind"));
    expect(kinds).toEqual(["reach", "reach", "problem"]);
  });
});

describe("Board keyboard", () => {
  it("is one tab stop: the grid, not its cells", () => {
    render(Board, base);
    expect(grid().getAttribute("tabindex")).toBe("0");
    for (const gridcell of within(grid()).getAllByRole("gridcell")) {
      expect(gridcell.hasAttribute("tabindex")).toBe(false);
    }
  });

  it("names the cell under the cursor as the active one", () => {
    render(Board, { ...base, cursor: [2, 1] as Cell });
    const active = grid().getAttribute("aria-activedescendant");
    expect(active).toBe(cell("2, 1, elevation 2").id);
  });

  it("has no active cell without a cursor", () => {
    render(Board, base);
    expect(grid().hasAttribute("aria-activedescendant")).toBe(false);
  });

  it.each([
    ["ArrowUp", [2, 0]],
    ["ArrowDown", [2, 2]],
    ["ArrowLeft", [1, 1]],
    ["ArrowRight", [3, 1]],
  ])("moves the cursor with %s", async (key, expected) => {
    const oncursor = vi.fn();
    render(Board, { ...base, cursor: [2, 1] as Cell, oncursor });
    await fireEvent.keyDown(grid(), { key });
    expect(oncursor).toHaveBeenCalledExactlyOnceWith(
      expected,
      expect.any(KeyboardEvent),
    );
  });

  it("stops at the edges", async () => {
    const oncursor = vi.fn();
    render(Board, { ...base, cursor: [0, 0] as Cell, oncursor });
    await fireEvent.keyDown(grid(), { key: "ArrowUp" });
    await fireEvent.keyDown(grid(), { key: "ArrowLeft" });
    expect(oncursor).not.toHaveBeenCalled();
  });

  it("starts at the first cell when there is no cursor yet", async () => {
    const oncursor = vi.fn();
    render(Board, { ...base, oncursor });
    await fireEvent.keyDown(grid(), { key: "ArrowRight" });
    expect(oncursor).toHaveBeenCalledExactlyOnceWith(
      [0, 0],
      expect.any(KeyboardEvent),
    );
  });

  it("keeps the page from scrolling under the arrows", async () => {
    render(Board, { ...base, cursor: [0, 0] as Cell });
    const event = new KeyboardEvent("keydown", {
      key: "ArrowDown",
      bubbles: true,
      cancelable: true,
    });
    grid().dispatchEvent(event);
    expect(event.defaultPrevented).toBe(true);
  });

  it("tells the cell the pointer is over, once for each cell, and when it leaves", async () => {
    const onhover = vi.fn();
    render(Board, { ...base, onhover });
    await fireEvent.pointerMove(grid(), middle([2, 1]));
    await fireEvent.pointerMove(grid(), {
      clientX: 2 * CELL + 3,
      clientY: CELL + 3,
    });
    await fireEvent.pointerMove(grid(), middle([3, 1]));
    await fireEvent.pointerLeave(grid());
    expect(onhover.mock.calls).toEqual([[[2, 1]], [[3, 1]], [null]]);
  });

  it.each(["Enter", " "])("acts on the cursor cell with %j", async (key) => {
    const oncell = vi.fn();
    render(Board, { ...base, cursor: [2, 1] as Cell, oncell });
    await fireEvent.keyDown(grid(), { key });
    expect(oncell).toHaveBeenCalledOnce();
    const [at, event] = oncell.mock.calls[0];
    expect(at).toEqual([2, 1]);
    expect(event).toBeInstanceOf(KeyboardEvent);
  });

  it("does nothing on Enter without a cursor", async () => {
    const oncell = vi.fn();
    render(Board, { ...base, oncell });
    await fireEvent.keyDown(grid(), { key: "Enter" });
    expect(oncell).not.toHaveBeenCalled();
  });

  it("hands Shift+arrow and the other keys it has no use for to its parent", async () => {
    const oncursor = vi.fn();
    const heard: KeyboardEvent[] = [];
    const { container } = render(Board, {
      ...base,
      cursor: [2, 1] as Cell,
      oncursor,
    });
    container.addEventListener("keydown", (event) => heard.push(event));
    await fireEvent.keyDown(grid(), { key: "ArrowRight", shiftKey: true });
    await fireEvent.keyDown(grid(), { key: "t" });
    expect(oncursor).not.toHaveBeenCalled();
    expect(heard.map((event) => event.key)).toEqual(["ArrowRight", "t"]);
    expect(heard.some((event) => event.defaultPrevented)).toBe(false);
  });

  it("starts again at the first cell when the cursor is off a smaller board", async () => {
    const oncursor = vi.fn();
    const props = { ...base, cursor: [5, 5] as Cell, oncursor };
    const { container, rerender } = render(Board, {
      ...props,
      board: { width: 8, height: 8 },
    });
    expect(grid().hasAttribute("aria-activedescendant")).toBe(true);
    await rerender(props);
    expect(grid().hasAttribute("aria-activedescendant")).toBe(false);
    expect(container.querySelector("[data-part='cursor']")).toBeNull();
    await fireEvent.keyDown(grid(), { key: "ArrowLeft" });
    expect(oncursor).toHaveBeenCalledExactlyOnceWith(
      [0, 0],
      expect.any(KeyboardEvent),
    );
    await fireEvent.keyDown(grid(), { key: "Enter" });
    expect(oncursor).toHaveBeenCalledOnce();
  });

  it("leaves the shortcuts of the browser alone", async () => {
    const oncursor = vi.fn();
    render(Board, { ...base, cursor: [2, 1] as Cell, oncursor });
    await fireEvent.keyDown(grid(), { key: "ArrowLeft", altKey: true });
    await fireEvent.keyDown(grid(), { key: "ArrowLeft", ctrlKey: true });
    await fireEvent.keyDown(grid(), { key: "ArrowLeft", metaKey: true });
    expect(oncursor).not.toHaveBeenCalled();
  });

  it("draws the cursor on its cell", async () => {
    const { container, rerender } = render(Board, base);
    expect(container.querySelector("[data-part='cursor']")).toBeNull();
    await rerender({ ...base, cursor: [2, 1] as Cell });
    const cursor = container.querySelector("[data-part='cursor']");
    expect(startsIn(cursor, [2, 1])).toBe(true);
  });
});

describe("Board pointer", () => {
  it("reports a click on a cell with the event", async () => {
    const oncell = vi.fn();
    render(Board, { ...base, oncell });
    await fireEvent.pointerDown(grid(), middle([2, 1]));
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(oncell).toHaveBeenCalledOnce();
    expect(oncell.mock.calls[0][0]).toEqual([2, 1]);
    expect(oncell.mock.calls[0][1]).toBeInstanceOf(PointerEvent);
  });

  it("reports a click on a token as a click on its cell, not a drag", async () => {
    const [oncell, ondragstart, ondrop] = [vi.fn(), vi.fn(), vi.fn()];
    render(Board, { ...base, oncell, ondragstart, ondrop });
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerUp(grid(), middle(knight.cell));
    expect(oncell.mock.calls.map((call) => call[0])).toEqual([knight.cell]);
    expect(ondragstart).not.toHaveBeenCalled();
    expect(ondrop).not.toHaveBeenCalled();
  });

  it("drops a token on the cell where the pointer is released", async () => {
    const [oncell, ondragstart, ondrop] = [vi.fn(), vi.fn(), vi.fn()];
    render(Board, { ...base, oncell, ondragstart, ondrop });
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerMove(grid(), { ...middle([1, 2]), buttons: 1 });
    await fireEvent.pointerMove(grid(), { ...middle([2, 1]), buttons: 1 });
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(ondragstart).toHaveBeenCalledExactlyOnceWith("knight");
    expect(ondrop).toHaveBeenCalledExactlyOnceWith("knight", [2, 1]);
    expect(oncell).not.toHaveBeenCalled();
  });

  it("starts the drag only once the pointer has moved a little", async () => {
    const ondragstart = vi.fn();
    render(Board, { ...base, ondragstart });
    const start = middle(knight.cell);
    await fireEvent.pointerDown(grid(), start);
    await fireEvent.pointerMove(grid(), {
      clientX: start.clientX + 2,
      clientY: start.clientY,
      buttons: 1,
    });
    expect(ondragstart).not.toHaveBeenCalled();
    await fireEvent.pointerMove(grid(), {
      clientX: start.clientX + 8,
      clientY: start.clientY,
      buttons: 1,
    });
    expect(ondragstart).toHaveBeenCalledOnce();
  });

  it("drops nothing when the pointer is released outside the board", async () => {
    const [oncell, ondrop] = [vi.fn(), vi.fn()];
    render(Board, { ...base, oncell, ondrop });
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerMove(grid(), {
      clientX: 500,
      clientY: 500,
      buttons: 1,
    });
    await fireEvent.pointerUp(grid(), { clientX: 500, clientY: 500 });
    expect(ondrop).not.toHaveBeenCalled();
    expect(oncell).not.toHaveBeenCalled();
  });

  it("drops nothing when the drag is cancelled", async () => {
    const ondrop = vi.fn();
    render(Board, { ...base, ondrop });
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerMove(grid(), { ...middle([2, 1]), buttons: 1 });
    await fireEvent.pointerCancel(grid(), middle([2, 1]));
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(ondrop).not.toHaveBeenCalled();
  });

  it("does not drag from an empty cell", async () => {
    const [ondragstart, ondrop] = [vi.fn(), vi.fn()];
    render(Board, { ...base, ondragstart, ondrop });
    await fireEvent.pointerDown(grid(), middle([3, 0]));
    await fireEvent.pointerMove(grid(), { ...middle([2, 1]), buttons: 1 });
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(ondragstart).not.toHaveBeenCalled();
    expect(ondrop).not.toHaveBeenCalled();
  });

  it("answers only the main button", async () => {
    const oncell = vi.fn();
    render(Board, { ...base, oncell });
    await fireEvent.pointerDown(grid(), { ...middle([2, 1]), button: 2 });
    await fireEvent.pointerUp(grid(), { ...middle([2, 1]), button: 2 });
    expect(oncell).not.toHaveBeenCalled();
  });

  it("shows the token being dragged and the cell it would land on", async () => {
    const { container } = render(Board, base);
    expect(container.querySelector("[data-part='drag']")).toBeNull();
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerMove(grid(), { ...middle([2, 1]), buttons: 1 });
    expect(container.querySelector("[data-part='drag']")).not.toBeNull();
    const target = container.querySelector("[data-part='drop-target']");
    expect(startsIn(target, [2, 1])).toBe(true);
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(container.querySelector("[data-part='drag']")).toBeNull();
    expect(container.querySelector("[data-part='drop-target']")).toBeNull();
  });

  it("counts a small drag that ends on the start cell as a click", async () => {
    const [oncell, ondragstart, ondragend, ondrop] = [
      vi.fn(),
      vi.fn(),
      vi.fn(),
      vi.fn(),
    ];
    render(Board, { ...base, oncell, ondragstart, ondragend, ondrop });
    const start = middle(knight.cell);
    await fireEvent.pointerDown(grid(), start);
    const nudged = { clientX: start.clientX + 6, clientY: start.clientY };
    await fireEvent.pointerMove(grid(), { ...nudged, buttons: 1 });
    await fireEvent.pointerUp(grid(), nudged);
    expect(oncell.mock.calls.map((call) => call[0])).toEqual([knight.cell]);
    expect(ondrop).not.toHaveBeenCalled();
    expect(ondragstart).toHaveBeenCalledOnce();
    expect(ondragend).toHaveBeenCalledOnce();
  });

  it("says the drag is over when it is released outside the board", async () => {
    const [ondragstart, ondragend] = [vi.fn(), vi.fn()];
    render(Board, { ...base, ondragstart, ondragend });
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerMove(grid(), {
      clientX: 500,
      clientY: 500,
      buttons: 1,
    });
    await fireEvent.pointerUp(grid(), { clientX: 500, clientY: 500 });
    expect(ondragend).toHaveBeenCalledOnce();
  });

  it("says the drag is over when it is cancelled, and when it is dropped it is not", async () => {
    const [ondrop, ondragend] = [vi.fn(), vi.fn()];
    render(Board, { ...base, ondrop, ondragend });
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerMove(grid(), { ...middle([2, 1]), buttons: 1 });
    await fireEvent.pointerCancel(grid());
    expect(ondragend).toHaveBeenCalledOnce();
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerMove(grid(), { ...middle([2, 1]), buttons: 1 });
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(ondrop).toHaveBeenCalledOnce();
    expect(ondragend).toHaveBeenCalledOnce();
  });

  it("cancels a drag on Escape", async () => {
    const [ondrop, ondragend] = [vi.fn(), vi.fn()];
    const { container } = render(Board, { ...base, ondrop, ondragend });
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerMove(grid(), { ...middle([2, 1]), buttons: 1 });
    await fireEvent.keyDown(grid(), { key: "Escape" });
    expect(ondragend).toHaveBeenCalledOnce();
    expect(container.querySelector("[data-part='drag']")).toBeNull();
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(ondrop).not.toHaveBeenCalled();
  });

  it("drops the press when the pointer moves with no button down", async () => {
    const [ondrop, ondragend] = [vi.fn(), vi.fn()];
    render(Board, { ...base, ondrop, ondragend });
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerMove(grid(), { ...middle([1, 2]), buttons: 1 });
    expect(ondragend).not.toHaveBeenCalled();
    await fireEvent.pointerMove(grid(), { ...middle([2, 1]), buttons: 0 });
    expect(ondragend).toHaveBeenCalledOnce();
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(ondrop).not.toHaveBeenCalled();
  });

  it("follows one pointer, and ignores a second one", async () => {
    const [oncell, ondrop] = [vi.fn(), vi.fn()];
    render(Board, { ...base, oncell, ondrop });
    await fireEvent.pointerDown(grid(), {
      ...middle(knight.cell),
      pointerId: 1,
    });
    await fireEvent.pointerDown(grid(), { ...middle([3, 0]), pointerId: 2 });
    await fireEvent.pointerUp(grid(), { ...middle([3, 0]), pointerId: 2 });
    expect(oncell).not.toHaveBeenCalled();
    await fireEvent.pointerUp(grid(), { ...middle(knight.cell), pointerId: 1 });
    expect(oncell.mock.calls.map((call) => call[0])).toEqual([knight.cell]);
  });
});

describe("Board strokes", () => {
  const strokes = () => ({
    onstrokestart: vi.fn(),
    onstroke: vi.fn(),
    onstrokeend: vi.fn(),
    oncell: vi.fn(),
    ondragstart: vi.fn(),
  });
  const cellsOf = (mock: ReturnType<typeof vi.fn>) =>
    mock.mock.calls.map((call) => call[0]);

  it("starts a stroke on the pressed cell and ends it on release", async () => {
    const calls = strokes();
    render(Board, { ...base, paint: true, ...calls });
    await fireEvent.pointerDown(grid(), middle([2, 1]));
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(cellsOf(calls.onstrokestart)).toEqual([[2, 1]]);
    expect(calls.onstrokestart.mock.calls[0][1]).toBeInstanceOf(PointerEvent);
    expect(calls.onstroke).not.toHaveBeenCalled();
    expect(calls.onstrokeend).toHaveBeenCalledOnce();
    expect(calls.oncell).not.toHaveBeenCalled();
  });

  it("reports each cell the pointer enters once", async () => {
    const calls = strokes();
    render(Board, { ...base, paint: true, ...calls });
    await fireEvent.pointerDown(grid(), middle([0, 1]));
    await fireEvent.pointerMove(grid(), { ...middle([0, 1]), buttons: 1 });
    await fireEvent.pointerMove(grid(), { ...middle([1, 1]), buttons: 1 });
    await fireEvent.pointerMove(grid(), {
      clientX: 1 * CELL + 2,
      clientY: 1 * CELL + 3,
      buttons: 1,
    });
    await fireEvent.pointerMove(grid(), { ...middle([2, 1]), buttons: 1 });
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(cellsOf(calls.onstroke)).toEqual([
      [1, 1],
      [2, 1],
    ]);
    expect(calls.onstroke.mock.calls[0][1]).toBeInstanceOf(PointerEvent);
  });

  it("leaves no gap when the pointer jumps", async () => {
    const calls = strokes();
    render(Board, { ...base, paint: true, ...calls });
    await fireEvent.pointerDown(grid(), middle([0, 0]));
    await fireEvent.pointerMove(grid(), { ...middle([3, 0]), buttons: 1 });
    await fireEvent.pointerUp(grid(), middle([3, 0]));
    expect(cellsOf(calls.onstrokestart)).toEqual([[0, 0]]);
    expect(cellsOf(calls.onstroke)).toEqual([
      [1, 0],
      [2, 0],
      [3, 0],
    ]);
    expect(calls.onstrokeend).toHaveBeenCalledOnce();
  });

  it("paints the cells up to the release even with no move in between", async () => {
    const calls = strokes();
    render(Board, { ...base, paint: true, ...calls });
    await fireEvent.pointerDown(grid(), middle([0, 0]));
    await fireEvent.pointerUp(grid(), middle([2, 0]));
    expect(cellsOf(calls.onstroke)).toEqual([
      [1, 0],
      [2, 0],
    ]);
  });

  it("goes on from the last cell after the pointer was outside the board", async () => {
    const calls = strokes();
    render(Board, { ...base, paint: true, ...calls });
    await fireEvent.pointerDown(grid(), middle([0, 0]));
    await fireEvent.pointerMove(grid(), {
      clientX: 500,
      clientY: 500,
      buttons: 1,
    });
    expect(calls.onstroke).not.toHaveBeenCalled();
    await fireEvent.pointerMove(grid(), { ...middle([1, 0]), buttons: 1 });
    expect(cellsOf(calls.onstroke)).toEqual([[1, 0]]);
  });

  it("ends the stroke when the pointer is released outside the board", async () => {
    const calls = strokes();
    render(Board, { ...base, paint: true, ...calls });
    await fireEvent.pointerDown(grid(), middle([0, 0]));
    await fireEvent.pointerUp(grid(), { clientX: 500, clientY: 500 });
    expect(calls.onstrokeend).toHaveBeenCalledOnce();
    expect(calls.onstroke).not.toHaveBeenCalled();
  });

  it("ends the stroke when it is cancelled or the button is let go elsewhere", async () => {
    const calls = strokes();
    render(Board, { ...base, paint: true, ...calls });
    await fireEvent.pointerDown(grid(), middle([0, 0]));
    await fireEvent.pointerCancel(grid());
    expect(calls.onstrokeend).toHaveBeenCalledOnce();
    await fireEvent.pointerDown(grid(), middle([0, 0]));
    await fireEvent.pointerMove(grid(), { ...middle([1, 0]), buttons: 0 });
    expect(calls.onstrokeend).toHaveBeenCalledTimes(2);
    expect(calls.onstroke).not.toHaveBeenCalled();
  });

  it("strokes over a token instead of dragging it", async () => {
    const calls = strokes();
    render(Board, { ...base, paint: true, ...calls });
    await fireEvent.pointerDown(grid(), middle(knight.cell));
    await fireEvent.pointerMove(grid(), { ...middle([2, 2]), buttons: 1 });
    await fireEvent.pointerUp(grid(), middle([2, 2]));
    expect(calls.ondragstart).not.toHaveBeenCalled();
    expect(cellsOf(calls.onstrokestart)).toEqual([knight.cell]);
    expect(cellsOf(calls.onstroke)).toEqual([
      [1, 2],
      [2, 2],
    ]);
  });

  it("is a click and a drag when not painting", async () => {
    const calls = strokes();
    render(Board, { ...base, ...calls });
    await fireEvent.pointerDown(grid(), middle([2, 1]));
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    expect(calls.onstrokestart).not.toHaveBeenCalled();
    expect(calls.oncell).toHaveBeenCalledOnce();
  });
});

describe("Board handle", () => {
  const handle = {
    cell: [2, 1] as Cell,
    facing: "left" as const,
    label: "Turn",
  };
  const handleOf = (container: HTMLElement) =>
    container.querySelector<SVGElement>("[data-part='handle']");

  it("is drawn in the corner of its cell, hidden from screen readers", () => {
    const { container } = render(Board, { ...base, handle });
    const drawn = handleOf(container);
    expect(drawn?.getAttribute("aria-hidden")).toBe("true");
    const [x, y] = (drawn?.getAttribute("transform") ?? "")
      .match(/-?[\d.]+/g)!
      .map(Number);
    expect(x).toBeGreaterThan(2 * CELL + CELL / 2);
    expect(x).toBeLessThan(3 * CELL);
    expect(y).toBeGreaterThan(CELL);
    expect(y).toBeLessThan(CELL + CELL / 2);
    expect(drawn?.querySelector("title")?.textContent).toBe("Turn");
  });

  it("is not drawn without one, nor while painting", () => {
    const none = render(Board, base);
    expect(handleOf(none.container)).toBeNull();
    none.unmount();
    const painting = render(Board, { ...base, handle, paint: true });
    expect(handleOf(painting.container)).toBeNull();
  });

  it("is only a click on the handle: not a click on the cell, a drag or a stroke", async () => {
    const calls = {
      onhandle: vi.fn(),
      oncell: vi.fn(),
      ondragstart: vi.fn(),
      onstrokestart: vi.fn(),
    };
    const { container } = render(Board, { ...base, handle, ...calls });
    const drawn = handleOf(container)!;
    await fireEvent.pointerDown(drawn, { ...middle([2, 1]) });
    await fireEvent.pointerMove(grid(), { ...middle([4, 1]), buttons: 1 });
    await fireEvent.pointerUp(grid(), middle([2, 1]));
    await fireEvent.click(drawn);
    expect(calls.onhandle).toHaveBeenCalledOnce();
    expect(calls.oncell).not.toHaveBeenCalled();
    expect(calls.ondragstart).not.toHaveBeenCalled();
    expect(calls.onstrokestart).not.toHaveBeenCalled();
  });
});
