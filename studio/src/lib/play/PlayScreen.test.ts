// @vitest-environment jsdom
import { fireEvent, render, screen, within } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import { battleView, legalCommands } from "./battle.fixture";
import { battle } from "./battle.svelte";
import PlayScreen from "./PlayScreen.svelte";

const calls = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
  DELETE: vi.fn(),
}));
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: calls,
}));

const ok = (data: unknown) => ({ data, response: new Response(null) });

// jsdom lacks what the board measures itself with.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

/** Starts a battle that the server answers with a view. */
async function begin(view = battleView()) {
  calls.POST.mockResolvedValueOnce(ok(view));
  await battle.start({
    scenario: view.scenario,
    seed: view.seed,
    controllers: view.controllers,
  });
}

beforeEach(() => {
  vi.resetAllMocks();
  calls.GET.mockResolvedValue(ok(["basic"]));
  calls.DELETE.mockResolvedValue(ok(undefined));
  battle.forget();
  project.library = [
    {
      kind: "scenarios",
      id: "close_quarters",
      path: "content/scenarios/close_quarters.json",
      name: "Close quarters",
      problems: 0,
      playable: true,
      unplayable_reason: null,
    },
  ];
  project.summary = {
    name: "Test",
    path: "/test",
    revision: 1,
    seed: 1,
    team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
    counts: {},
    problems: 0,
  };
});

describe("PlayScreen", () => {
  it("asks how to set up a battle while there is none", () => {
    render(PlayScreen);
    expect(screen.getByRole("heading", { name: "New battle" })).toBeTruthy();
    expect(screen.queryByRole("grid", { name: "Board" })).toBeNull();
  });

  it("shows the turn strip and the battle board once it has started", async () => {
    await begin();
    render(PlayScreen);
    expect(screen.getByRole("list", { name: "Turn order" })).toBeTruthy();
    const board = screen.getByRole("grid", { name: "Board" });
    expect(within(board).getAllByRole("gridcell")).toHaveLength(12);
    expect(
      within(board).getByRole("img", {
        name: "Iron Knight, player",
        hidden: true,
      }),
    ).toBeTruthy();
    expect(screen.getByText(/Close quarters/)).toBeTruthy();
    expect(screen.getByText(/Seed 7/)).toBeTruthy();
  });

  it("puts each unit on its cell, KO ones included, and none that left the field", async () => {
    const view = battleView();
    view.state.units[1] = { ...view.state.units[1], status: "ko", hp: 0 };
    view.state.units.push({
      ...view.state.units[0],
      id: "mage",
      name: "Mage",
      status: "reserve",
      position: null,
    });
    await begin(view);
    render(PlayScreen);
    const board = screen.getByRole("grid", { name: "Board" });
    expect(
      within(board).getByRole("img", {
        name: "Goblin, opponent, KO, charging Fireball",
        hidden: true,
      }),
    ).toBeTruthy();
    expect(
      within(board).queryByRole("img", { name: /Mage/, hidden: true }),
    ).toBeNull();
  });

  it("draws the zones that are on the board now, not the ones it started with", async () => {
    const view = battleView();
    view.state.board = {
      width: 4,
      height: 3,
      zones: [{ zone: "ice", cell: [0, 0], turns: null }],
    };
    view.state.zones = [
      { zone: "lava", name: "Lava", cell: [1, 1], turns: 2, source: "goblin" },
    ];
    await begin(view);
    const { container } = render(PlayScreen);
    const zones = [...container.querySelectorAll("[data-part='zone']")];
    expect(zones.map((zone) => zone.getAttribute("data-zone"))).toEqual([
      "lava",
    ]);
  });

  it("lists the units in place of the board when the battle has no grid", async () => {
    const view = battleView();
    view.state.board = null;
    for (const unit of view.state.units) unit.position = null;
    await begin(view);
    render(PlayScreen);
    expect(screen.queryByRole("grid", { name: "Board" })).toBeNull();
    expect(screen.getByRole("list", { name: "Player" })).toBeTruthy();
    expect(screen.getByRole("list", { name: "Opponent" })).toBeTruthy();
  });

  it("goes back to the setup, and deletes the battle, on New battle", async () => {
    await begin();
    render(PlayScreen);
    await fireEvent.click(screen.getByRole("button", { name: "New battle" }));
    expect(screen.getByRole("heading", { name: "New battle" })).toBeTruthy();
    expect(battle.view).toBeNull();
    expect(calls.DELETE).toHaveBeenCalledTimes(1);
  });

  it("deletes the battle when the screen is left", async () => {
    await begin();
    const { unmount } = render(PlayScreen);
    unmount();
    expect(battle.view).toBeNull();
    expect(calls.DELETE).toHaveBeenCalledWith("/api/battles/{battle_id}", {
      params: { path: { battle_id: "b1" }, query: { project: "/test" } },
    });
  });

  it("says why a call failed, until it is dismissed", async () => {
    await begin();
    calls.POST.mockResolvedValue({
      error: { error: { message: "It is not the unit's turn" } },
      response: new Response(null, { status: 422 }),
    });
    render(PlayScreen);
    await battle.step();
    expect(await screen.findByText("It is not the unit's turn")).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByText("It is not the unit's turn")).toBeNull();
  });
});

/** The point at the middle of a cell, in client coordinates: jsdom's cells are 24 px. */
const middle = ([x, y]: [number, number]) => ({
  clientX: x * 24 + 12,
  clientY: y * 24 + 12,
});

const kinds = (container: HTMLElement, kind: string) =>
  container.querySelectorAll(`[data-part='highlight'][data-kind='${kind}']`);

/** The requests sent so far to an address ending so. */
const sent = (end: string) =>
  calls.POST.mock.calls.filter(([url]) => String(url).endsWith(end));

describe("PlayScreen commands", () => {
  async function commanding(view = battleView({ commands: legalCommands() })) {
    await begin(view);
    return render(PlayScreen);
  }

  it("offers the commands of the unit in turn", async () => {
    await commanding();
    const bar = screen.getByRole("toolbar", { name: "Unit commands" });
    expect(within(bar).getByRole("button", { name: /^Move/ })).toBeTruthy();
    expect(within(bar).getByRole("button", { name: /^Fireball/ })).toBeTruthy();
  });

  it("offers none while a controller is due, and says who commands", async () => {
    await commanding(battleView({ due: "controller" }));
    expect(screen.queryByRole("toolbar", { name: "Unit commands" })).toBeNull();
    expect(screen.getByText(/controller commands/)).toBeTruthy();
  });

  it("moves to the cell clicked after Move, and shows the path while it is hovered", async () => {
    const { container } = await commanding();
    await fireEvent.click(screen.getByRole("button", { name: /^Move/ }));
    expect(kinds(container, "reach")).toHaveLength(2);
    const board = screen.getByRole("grid", { name: "Board" });
    await fireEvent.pointerMove(board, middle([2, 1]));
    expect(kinds(container, "selection")).toHaveLength(4);
    calls.POST.mockResolvedValue(ok(battleView({ cursor: 1 })));
    await fireEvent.pointerDown(board, middle([2, 1]));
    await fireEvent.pointerUp(board, middle([2, 1]));
    expect(calls.POST).toHaveBeenCalledWith(
      "/api/battles/{battle_id}/commands",
      expect.objectContaining({
        body: {
          command: {
            type: "move",
            unit: "knight",
            path: [
              [0, 1],
              [1, 1],
              [2, 1],
            ],
          },
        },
      }),
    );
  });

  it("shows the area and the recipients of an aim, and uses the skill on a click", async () => {
    const { container } = await commanding();
    await fireEvent.click(screen.getByRole("button", { name: /^Strike/ }));
    const board = screen.getByRole("grid", { name: "Board" });
    await fireEvent.pointerMove(board, middle([3, 1]));
    expect(kinds(container, "area")).toHaveLength(2);
    expect(screen.getByText("Goblin (back)")).toBeTruthy();
    calls.POST.mockResolvedValue(ok(battleView({ cursor: 1 })));
    await fireEvent.pointerDown(board, middle([3, 1]));
    await fireEvent.pointerUp(board, middle([3, 1]));
    const [, request] = calls.POST.mock.calls.find(
      ([url]) => url === "/api/battles/{battle_id}/commands",
    )!;
    expect(request.body.command).toEqual({
      type: "skill",
      unit: "knight",
      skill: "strike",
      aim: [3, 1],
    });
  });

  it("drops the choice on Escape, and marks nothing then", async () => {
    const { container } = await commanding();
    await fireEvent.keyDown(window, { key: "m" });
    expect(kinds(container, "reach")).toHaveLength(2);
    await fireEvent.keyDown(window, { key: "Escape" });
    expect(kinds(container, "reach")).toHaveLength(0);
  });

  it("selects the unit clicked for the details when nothing is being aimed", async () => {
    await commanding();
    expect(screen.getByRole("heading", { name: "Iron Knight" })).toBeTruthy();
    const board = screen.getByRole("grid", { name: "Board" });
    await fireEvent.pointerDown(board, middle([3, 1]));
    await fireEvent.pointerUp(board, middle([3, 1]));
    expect(screen.getByRole("heading", { name: "Goblin" })).toBeTruthy();
    await fireEvent.pointerDown(board, middle([2, 2]));
    await fireEvent.pointerUp(board, middle([2, 2]));
    expect(screen.getByRole("heading", { name: "Cell 2, 2" })).toBeTruthy();
  });

  it("aims at the unit named in the list when there is no grid", async () => {
    const view = battleView({
      commands: legalCommands({
        moves: [],
        skills: [
          {
            skill: "strike",
            name: "Strike",
            problem: null,
            aims: [
              {
                aim: null,
                target: "goblin",
                area: [],
                recipients: [{ unit: "goblin", direction: null }],
              },
            ],
          },
        ],
        end_turn: [null],
      }),
    });
    view.state.board = null;
    for (const unit of view.state.units) unit.position = null;
    await commanding(view);
    expect(screen.queryByRole("button", { name: /^Move/ })).toBeNull();
    await fireEvent.click(screen.getByRole("button", { name: /^Strike/ }));
    calls.POST.mockResolvedValue(ok(battleView({ cursor: 1 })));
    await fireEvent.click(screen.getByRole("button", { name: "Goblin" }));
    const [, request] = calls.POST.mock.calls.find(
      ([url]) => url === "/api/battles/{battle_id}/commands",
    )!;
    expect(request.body.command).toEqual({
      type: "skill",
      unit: "knight",
      skill: "strike",
      target: "goblin",
    });
  });

  it("does not use a skill with nothing to aim when a cell or a unit is clicked to look at it", async () => {
    const roar = {
      skill: "roar",
      name: "Roar",
      problem: null,
      aims: [
        {
          aim: null,
          target: null,
          area: [],
          recipients: [{ unit: "goblin", direction: null }],
        },
      ],
    };
    await commanding(
      battleView({ commands: legalCommands({ skills: [roar] }) }),
    );
    await fireEvent.click(screen.getByRole("button", { name: /^Roar/ }));
    const board = screen.getByRole("grid", { name: "Board" });
    await fireEvent.pointerDown(board, middle([3, 1]));
    await fireEvent.pointerUp(board, middle([3, 1]));
    expect(screen.getByRole("heading", { name: "Goblin" })).toBeTruthy();
    await fireEvent.pointerDown(board, middle([2, 2]));
    await fireEvent.pointerUp(board, middle([2, 2]));
    expect(screen.getByRole("heading", { name: "Cell 2, 2" })).toBeTruthy();
    expect(sent("/commands")).toHaveLength(0);
  });

  it("does not use it either when the name of a unit in the list is clicked", async () => {
    const roar = {
      skill: "roar",
      name: "Roar",
      problem: null,
      aims: [{ aim: null, target: null, area: [], recipients: [] }],
    };
    const view = battleView({
      commands: legalCommands({ moves: [], skills: [roar], end_turn: [null] }),
    });
    view.state.board = null;
    for (const unit of view.state.units) unit.position = null;
    await commanding(view);
    await fireEvent.click(screen.getByRole("button", { name: /^Roar/ }));
    await fireEvent.click(screen.getByRole("button", { name: "Goblin" }));
    expect(screen.getByRole("heading", { name: "Goblin" })).toBeTruthy();
    expect(sent("/commands")).toHaveLength(0);
  });
});
