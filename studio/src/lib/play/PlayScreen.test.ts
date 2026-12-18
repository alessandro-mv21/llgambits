// @vitest-environment jsdom
import { fireEvent, render, screen, within } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import { battleView } from "./battle.fixture";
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
