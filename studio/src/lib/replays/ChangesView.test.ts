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
import { battleView, eventView } from "../play/battle.fixture";
import { battle } from "../play/battle.svelte";
import { project } from "../state/project.svelte";
import ChangesView from "./ChangesView.svelte";

const calls = vi.hoisted(() => ({
  POST: vi.fn(),
  DELETE: vi.fn(),
}));
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: calls,
}));

HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

const ok = (data: unknown) => ({ data, response: new Response(null) });
const changes = (over: object = {}) => ({
  index: 2,
  refused: null,
  old_events: [eventView(5, { text: "Pippo hits Goblin for 4" })],
  new_events: [
    eventView(5, { text: "Pippo hits Goblin for 6" }),
    eventView(6, { text: "Goblin is burning" }),
  ],
  battle: battleView({ id: "c1", origin: "Replay a, with changes" }),
  ...over,
});

/** Holds a battle in the store, as the Play screen does. */
async function begin() {
  calls.POST.mockResolvedValueOnce(ok(battleView()));
  await battle.start({
    scenario: "close_quarters",
    seed: 7,
    controllers: { player: "manual", opponent: "manual" },
  });
}

beforeEach(() => {
  battle.forget();
  vi.resetAllMocks();
  calls.DELETE.mockResolvedValue(ok(undefined));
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
afterEach(cleanup);

describe("ChangesView", () => {
  it("shows the events of the first command that differs, before and now", async () => {
    calls.POST.mockResolvedValue(ok(changes()));
    render(ChangesView, {
      source: { replay: "a" },
      onplay: vi.fn(),
      onclose: vi.fn(),
    });
    expect(await screen.findByText("Command 3")).toBeTruthy();
    const before = screen.getByRole("list", { name: "Recorded content" });
    const now = screen.getByRole("list", { name: "Current content" });
    expect(within(before).getAllByRole("listitem")).toHaveLength(1);
    expect(within(before).getByText("Pippo hits Goblin for 4")).toBeTruthy();
    expect(within(now).getAllByRole("listitem")).toHaveLength(2);
    expect(within(now).getByText("Goblin is burning")).toBeTruthy();
  });

  it("says why the current content refuses the command", async () => {
    calls.POST.mockResolvedValue(
      ok(changes({ refused: "Out of range", new_events: [] })),
    );
    render(ChangesView, {
      source: { battle: "b1" },
      onplay: vi.fn(),
      onclose: vi.fn(),
    });
    expect((await screen.findByRole("status")).textContent).toContain(
      "Out of range",
    );
    expect(calls.POST).toHaveBeenCalledWith(
      "/api/battles/{battle_id}/changes",
      {
        params: { path: { battle_id: "b1" }, query: { project: "/test" } },
      },
    );
  });

  it("says when nothing differs", async () => {
    calls.POST.mockResolvedValue(
      ok(changes({ index: null, old_events: [], new_events: [] })),
    );
    render(ChangesView, {
      source: { replay: "a" },
      onplay: vi.fn(),
      onclose: vi.fn(),
    });
    expect(await screen.findByText("No differences")).toBeTruthy();
  });

  it("says when the start differs", async () => {
    calls.POST.mockResolvedValue(ok(changes({ index: null })));
    render(ChangesView, {
      source: { replay: "a" },
      onplay: vi.fn(),
      onclose: vi.fn(),
    });
    expect(await screen.findByText("Start of the battle")).toBeTruthy();
  });

  it("takes the new battle to Play on Keep playing", async () => {
    calls.POST.mockResolvedValue(ok(changes()));
    const onplay = vi.fn();
    render(ChangesView, { source: { replay: "a" }, onplay, onclose: vi.fn() });
    await fireEvent.click(
      await screen.findByRole("button", { name: "Keep playing" }),
    );
    expect(battle.view?.id).toBe("c1");
    expect(battle.view?.origin).toBe("Replay a, with changes");
    expect(onplay).toHaveBeenCalledTimes(1);
    expect(calls.DELETE).not.toHaveBeenCalled();
  });

  it("lets the new battle go when the view is closed without keeping it", async () => {
    calls.POST.mockResolvedValue(ok(changes()));
    const onclose = vi.fn();
    render(ChangesView, { source: { replay: "a" }, onplay: vi.fn(), onclose });
    await fireEvent.click(await screen.findByRole("button", { name: "Close" }));
    await waitFor(() => expect(onclose).toHaveBeenCalled());
    expect(calls.DELETE).toHaveBeenCalledWith("/api/battles/{battle_id}", {
      params: { path: { battle_id: "c1" }, query: { project: "/test" } },
    });
  });

  it("says why the changes could not be had", async () => {
    calls.POST.mockResolvedValue({
      error: { error: { message: "Scenario x is not playable" } },
      response: new Response(null, { status: 422 }),
    });
    render(ChangesView, {
      source: { replay: "a" },
      onplay: vi.fn(),
      onclose: vi.fn(),
    });
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Scenario x is not playable",
    );
    expect(screen.queryByRole("button", { name: "Keep playing" })).toBeNull();
  });

  it("marks the battle lost, and closes, when the server no longer has it", async () => {
    await begin();
    calls.POST.mockResolvedValue({
      error: { error: { message: "No such battle" } },
      response: new Response(null, { status: 404 }),
    });
    const onclose = vi.fn();
    render(ChangesView, { source: { battle: "b1" }, onplay: vi.fn(), onclose });
    await waitFor(() => expect(battle.lost).toBe(true));
    await waitFor(() => expect(onclose).toHaveBeenCalled());
  });

  it("shows a replay the server cannot find as an error, not as a lost battle", async () => {
    calls.POST.mockResolvedValue({
      error: { error: { message: 'No replay named "a"' } },
      response: new Response(null, { status: 404 }),
    });
    render(ChangesView, {
      source: { replay: "a" },
      onplay: vi.fn(),
      onclose: vi.fn(),
    });
    expect((await screen.findByRole("alert")).textContent).toContain(
      'No replay named "a"',
    );
    expect(battle.lost).toBe(false);
  });
});
