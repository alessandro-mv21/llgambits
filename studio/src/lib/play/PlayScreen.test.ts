// @vitest-environment jsdom
import { fireEvent, render, screen, within } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import {
  battleView,
  eventView,
  legalCommands,
  logGroup,
} from "./battle.fixture";
import { battle } from "./battle.svelte";
import PlayScreen from "./PlayScreen.svelte";

const calls = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
  PUT: vi.fn(),
  DELETE: vi.fn(),
}));
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: calls,
}));

const ok = (data: unknown) => ({ data, response: new Response(null) });

HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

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
  // The battle the last test left is let go before the calls are counted again.
  battle.forget();
  vi.resetAllMocks();
  calls.GET.mockResolvedValue(ok(["basic"]));
  calls.DELETE.mockResolvedValue(ok(undefined));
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
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    expect(screen.getByRole("heading", { name: "New battle" })).toBeTruthy();
    expect(screen.queryByRole("grid", { name: "Board" })).toBeNull();
  });

  it("shows the turn strip and the battle board once it has started", async () => {
    await begin();
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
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
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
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
    const { container } = render(PlayScreen, {
      onchanges: vi.fn(),
      ondesign: vi.fn(),
    });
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
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    expect(screen.queryByRole("grid", { name: "Board" })).toBeNull();
    expect(screen.getByRole("list", { name: "Player" })).toBeTruthy();
    expect(screen.getByRole("list", { name: "Opponent" })).toBeTruthy();
  });

  it("goes back to the setup, and deletes the battle, on New battle", async () => {
    await begin();
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    await fireEvent.click(screen.getByRole("button", { name: "New battle" }));
    expect(screen.getByRole("heading", { name: "New battle" })).toBeTruthy();
    expect(battle.view).toBeNull();
    expect(calls.DELETE).toHaveBeenCalledTimes(1);
  });

  it("keeps the battle when the screen is left, and stops it playing", async () => {
    await begin(battleView({ due: "controller" }));
    const { unmount } = render(PlayScreen, {
      onchanges: vi.fn(),
      ondesign: vi.fn(),
    });
    battle.play();
    unmount();
    expect(battle.running).toBe(false);
    expect(battle.view?.id).toBe("b1");
    expect(calls.DELETE).not.toHaveBeenCalled();
  });

  it("says why a call failed, until it is dismissed", async () => {
    await begin();
    calls.POST.mockResolvedValue({
      error: { error: { message: "It is not the unit's turn" } },
      response: new Response(null, { status: 422 }),
    });
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    await battle.step();
    expect(await screen.findByText("It is not the unit's turn")).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByText("It is not the unit's turn")).toBeNull();
  });

  it("shows the path and the details of a failure", async () => {
    await begin();
    calls.POST.mockResolvedValue({
      error: {
        error: {
          message: 'Something went wrong: the controller "mine" failed',
          path: "controllers/mine.py",
          details: "ZeroDivisionError: division by zero",
        },
      },
      response: new Response(null, { status: 500 }),
    });
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    await battle.step();
    expect(await screen.findByText("controllers/mine.py")).toBeTruthy();
    expect(screen.getByText(/ZeroDivisionError/)).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.queryByText(/ZeroDivisionError/)).toBeNull();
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
    return render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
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
            summary: "",
            description: "",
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
      summary: "",
      description: "",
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
      summary: "",
      description: "",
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

describe("PlayScreen log and playback", () => {
  const talk = eventView(3, {
    kind: "dialogue",
    text: "The Elder speaks",
    data: { id: null, lines: [{ speaker: "Elder", unit: null, text: "Run." }] },
  });
  const played = (over: Partial<ReturnType<typeof battleView>> = {}) =>
    battleView({
      cursor: 2,
      total: 3,
      due: "controller",
      log: [
        logGroup(null, [eventView(0, { text: "The battle starts" })]),
        logGroup(
          0,
          [eventView(1, { text: "Knight steps" })],
          "Moves to (1, 1)",
        ),
        logGroup(1, [talk], "Ends the turn"),
      ],
      ...over,
    });

  it("goes to the state after a command when its group in the log is clicked", async () => {
    await begin(played());
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    calls.POST.mockResolvedValue(ok(played({ cursor: 1 })));
    await fireEvent.click(screen.getByRole("button", { name: /Moves to/ }));
    const [, request] = calls.POST.mock.calls.find(([url]) =>
      String(url).endsWith("/goto"),
    )!;
    expect(request.body).toEqual({ index: 1 });
  });

  it("goes back one command on Z", async () => {
    await begin(played());
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    calls.POST.mockResolvedValue(ok(played({ cursor: 1 })));
    await fireEvent.keyDown(window, { key: "z" });
    const [, request] = calls.POST.mock.calls.find(([url]) =>
      String(url).endsWith("/goto"),
    )!;
    expect(request.body).toEqual({ index: 1 });
  });

  it("shows the dialogue of the last command until it is clicked", async () => {
    await begin(played());
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    const line = screen.getByRole("button", { name: /Run\./ });
    await fireEvent.click(line);
    expect(screen.queryByRole("button", { name: /Run\./ })).toBeNull();
  });

  it("shows the summary when the battle is over, with its outcome", async () => {
    const view = played({ due: "over" });
    view.state.turn = null;
    view.state.outcome = {
      result: "defeat",
      reason: "no_one_can_act",
      turns: 7,
      objectives: [],
    };
    await begin(view);
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    expect(screen.getByRole("heading", { name: "Defeat" })).toBeTruthy();
    calls.POST.mockResolvedValueOnce(ok(battleView({ id: "b2" })));
    await fireEvent.click(
      screen.getByRole("button", { name: "Restart battle" }),
    );
    await vi.waitFor(() => expect(battle.view?.id).toBe("b2"));
  });

  it("names where the battle comes from in its header", async () => {
    await begin(battleView({ origin: "Replay close_quarters_7" }));
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    expect(screen.getByText(/Replay close_quarters_7/)).toBeTruthy();
  });

  it("saves the battle as a replay from the controls, and says so", async () => {
    await begin(played());
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    calls.PUT.mockResolvedValue(ok({ name: "close_quarters_7" }));
    await fireEvent.click(screen.getByRole("button", { name: "Save replay" }));
    const name = (await screen.findByLabelText("Name")) as HTMLInputElement;
    expect(name.value).toBe("close_quarters_7");
    await fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(
      await screen.findByText("Saved replay close_quarters_7"),
    ).toBeTruthy();
    expect(calls.PUT).toHaveBeenCalledWith(
      "/api/replays/{name}",
      expect.objectContaining({ body: { battle: "b1" } }),
    );
  });

  it("asks for replay with changes from the stale notice and from the summary", async () => {
    const onchanges = vi.fn();
    await begin(played({ stale: true }));
    const { unmount } = render(PlayScreen, { onchanges, ondesign: vi.fn() });
    await fireEvent.click(
      screen.getByRole("button", { name: "Replay with changes" }),
    );
    expect(onchanges).toHaveBeenLastCalledWith({ battle: "b1" });
    unmount();
    const over = played({ due: "over" });
    over.state.turn = null;
    over.state.outcome = {
      result: "draw",
      reason: "turn_limit",
      turns: 9,
      objectives: [],
    };
    await begin(over);
    render(PlayScreen, { onchanges, ondesign: vi.fn() });
    await fireEvent.click(
      screen.getByRole("button", { name: "Replay with changes" }),
    );
    expect(onchanges).toHaveBeenCalledTimes(2);
  });

  it("has the Log, Replays and Batch tabs below the battle", async () => {
    await begin(played());
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    const tabs = screen
      .getAllByRole("tab")
      .map((tab) => tab.textContent?.trim());
    expect(tabs).toEqual(["Log", "Replays", "Batch"]);
    calls.GET.mockResolvedValue(ok([]));
    await fireEvent.click(screen.getByRole("tab", { name: "Replays" }));
    expect(await screen.findByText(/No replays yet/)).toBeTruthy();
  });

  it("says so when the code of a tab cannot be loaded", async () => {
    vi.doMock("../batch/BatchPanel.svelte", () => {
      throw new Error("chunk gone");
    });
    try {
      await begin(played());
      render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
      await fireEvent.click(screen.getByRole("tab", { name: "Batch" }));
      expect(
        await screen.findByText(/The Batch panel could not be loaded/),
      ).toBeTruthy();
    } finally {
      vi.doUnmock("../batch/BatchPanel.svelte");
    }
  });

  it("steps on Space and pauses a battle that plays itself", async () => {
    await begin(played());
    render(PlayScreen, { onchanges: vi.fn(), ondesign: vi.fn() });
    calls.POST.mockResolvedValue(ok(played({ cursor: 3 })));
    await fireEvent.keyDown(window, { key: " " });
    expect(sent("/step")).toHaveLength(1);
    await fireEvent.click(screen.getByRole("button", { name: "Run" }));
    expect(screen.getByRole("button", { name: "Pause" })).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Pause" }));
    expect(screen.getByRole("button", { name: "Run" })).toBeTruthy();
  });
});

describe("PlayScreen animation", () => {
  const heal = eventView(2, {
    kind: "heal",
    subject: "knight",
    data: { amount: 5, hp: 40 },
  });
  const after = (cursor: number) =>
    battleView({
      cursor,
      total: 2,
      log: [
        logGroup(null, []),
        logGroup(cursor - 1, [heal], `Command ${cursor - 1}`),
      ],
    });
  const floats = (container: HTMLElement) =>
    [...container.querySelectorAll("[data-part='float']")].map((element) =>
      element.textContent?.trim(),
    );

  beforeEach(() => {
    battle.speed = "normal";
  });

  it("floats the number of the command just carried out, until a click skips it", async () => {
    await begin(battleView({ cursor: 0, total: 2 }));
    const { container } = render(PlayScreen, {
      onchanges: vi.fn(),
      ondesign: vi.fn(),
    });
    calls.POST.mockResolvedValue(ok(after(1)));
    await battle.step();
    await vi.waitFor(() => expect(floats(container)).toEqual(["+5"]));
    await fireEvent.pointerDown(window);
    expect(floats(container)).toEqual([]);
  });

  it("shows nothing at speed off, nor when going back in the history", async () => {
    await begin(battleView({ cursor: 0, total: 2 }));
    const { container } = render(PlayScreen, {
      onchanges: vi.fn(),
      ondesign: vi.fn(),
    });
    battle.speed = "off";
    calls.POST.mockResolvedValue(ok(after(1)));
    await battle.step();
    expect(floats(container)).toEqual([]);

    battle.speed = "normal";
    calls.POST.mockResolvedValue(ok(after(2)));
    await battle.step();
    await vi.waitFor(() => expect(floats(container)).toEqual(["+5"]));
    await fireEvent.pointerDown(window);
    calls.POST.mockResolvedValue(ok(after(1)));
    await battle.goto(1);
    expect(floats(container)).toEqual([]);
  });
});

describe("PlayScreen when the server lost the battle", () => {
  async function lose(ondesign = vi.fn()) {
    await begin();
    render(PlayScreen, { onchanges: vi.fn(), ondesign });
    battle.markLost();
    return ondesign;
  }

  it("says so in place of the battle, with a way back and a way to start again", async () => {
    await lose();
    expect(
      await screen.findByText(
        "This battle is no longer on the server (it restarts empty). Start it again from its scenario.",
      ),
    ).toBeTruthy();
    expect(screen.queryByRole("grid", { name: "Board" })).toBeNull();
    expect(screen.queryByText(/No such battle/)).toBeNull();
    expect(screen.getByRole("button", { name: "Back to Design" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Start again" })).toBeTruthy();
  });

  it("starts the same battle again", async () => {
    await lose();
    calls.POST.mockResolvedValueOnce(ok(battleView({ id: "b2" })));
    await fireEvent.click(
      await screen.findByRole("button", { name: "Start again" }),
    );
    expect(await screen.findByRole("grid", { name: "Board" })).toBeTruthy();
    expect(battle.view?.id).toBe("b2");
    expect(calls.POST).toHaveBeenLastCalledWith(
      "/api/battles",
      expect.objectContaining({
        body: {
          scenario: "close_quarters",
          seed: 7,
          controllers: expect.any(Object),
        },
      }),
    );
  });

  it("goes back to Design and lets the battle go", async () => {
    const ondesign = await lose();
    await fireEvent.click(
      await screen.findByRole("button", { name: "Back to Design" }),
    );
    expect(ondesign).toHaveBeenCalledTimes(1);
    expect(battle.view).toBeNull();
    expect(battle.lost).toBe(false);
  });
});
