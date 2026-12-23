import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import { project } from "../state/project.svelte";
import { battleView, eventView, logGroup } from "./battle.fixture";
import { battle } from "./battle.svelte";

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
const refused = (message: string, status = 422) => ({
  error: { error: { message } },
  response: new Response(null, { status }),
});

/** A call that answers when the test says so. */
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => (resolve = r));
  return { promise, resolve };
}

const setup = {
  scenario: "close_quarters",
  seed: 7,
  controllers: { player: "manual", opponent: "basic" },
};

beforeEach(() => {
  vi.resetAllMocks();
  calls.DELETE.mockResolvedValue(ok(undefined));
  battle.forget();
  battle.speed = "normal";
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

describe("start", () => {
  it("posts the setup of the open project and holds the view", async () => {
    calls.POST.mockResolvedValue(ok(battleView()));
    await battle.start(setup);
    expect(calls.POST).toHaveBeenCalledWith("/api/battles", {
      params: { query: { project: "/test" } },
      body: setup,
    });
    expect(battle.view?.id).toBe("b1");
    expect(battle.error).toBeNull();
  });

  it("keeps the reason a battle was refused for and holds no view", async () => {
    calls.POST.mockResolvedValue(refused("The scenario cannot be played"));
    await battle.start(setup);
    expect(battle.view).toBeNull();
    expect(battle.error?.message).toBe("The scenario cannot be played");
  });

  it("deletes the battle it replaces", async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView()));
    await battle.start(setup);
    calls.POST.mockResolvedValueOnce(ok(battleView({ id: "b2" })));
    await battle.start(setup);
    expect(battle.view?.id).toBe("b2");
    expect(calls.DELETE).toHaveBeenCalledWith("/api/battles/{battle_id}", {
      params: { path: { battle_id: "b1" }, query: { project: "/test" } },
    });
  });

  it("forgets a battle that was started when the screen had already left", async () => {
    const answer = deferred<unknown>();
    calls.POST.mockReturnValue(answer.promise);
    const starting = battle.start(setup);
    battle.forget();
    answer.resolve(ok(battleView()));
    await starting;
    expect(battle.view).toBeNull();
    expect(calls.DELETE).toHaveBeenCalledWith("/api/battles/{battle_id}", {
      params: { path: { battle_id: "b1" }, query: { project: "/test" } },
    });
  });
});

describe("the calls of a battle", () => {
  beforeEach(async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView()));
    await battle.start(setup);
    calls.POST.mockReset();
  });

  it("gives a command and holds the view that answers", async () => {
    calls.POST.mockResolvedValue(ok(battleView({ cursor: 1, total: 1 })));
    await battle.command({ type: "end_turn", unit: "knight", facing: null });
    expect(calls.POST).toHaveBeenCalledWith(
      "/api/battles/{battle_id}/commands",
      {
        params: { path: { battle_id: "b1" }, query: { project: "/test" } },
        body: { command: { type: "end_turn", unit: "knight", facing: null } },
      },
    );
    expect(battle.view?.cursor).toBe(1);
  });

  it("steps, runs and goes to a point of the history", async () => {
    calls.POST.mockResolvedValue(ok(battleView({ cursor: 2, total: 2 })));
    await battle.step();
    await battle.run();
    await battle.goto(1);
    expect(calls.POST.mock.calls.map(([url]) => url)).toEqual([
      "/api/battles/{battle_id}/step",
      "/api/battles/{battle_id}/run",
      "/api/battles/{battle_id}/goto",
    ]);
    expect(calls.POST.mock.calls[2][1].body).toEqual({ index: 1 });
  });

  it("keeps the battle when a command is refused, and says why", async () => {
    calls.POST.mockResolvedValue(refused("It is not the unit's turn"));
    await battle.step();
    expect(battle.view?.id).toBe("b1");
    expect(battle.error?.message).toBe("It is not the unit's turn");
    battle.dismissError();
    expect(battle.error).toBeNull();
  });

  it("sends one request at a time: a later call waits for the one before", async () => {
    const first = deferred<unknown>();
    calls.POST.mockReturnValueOnce(first.promise);
    calls.POST.mockResolvedValueOnce(ok(battleView({ cursor: 2 })));
    const one = battle.step();
    const two = battle.step();
    await Promise.resolve();
    await Promise.resolve();
    expect(calls.POST).toHaveBeenCalledTimes(1);
    expect(battle.busy).toBe(true);
    first.resolve(ok(battleView({ cursor: 1 })));
    await Promise.all([one, two]);
    expect(calls.POST).toHaveBeenCalledTimes(2);
    expect(battle.view?.cursor).toBe(2);
    expect(battle.busy).toBe(false);
  });

  it("goes on with the next call after one that failed", async () => {
    calls.POST.mockResolvedValueOnce(refused("No"));
    calls.POST.mockResolvedValueOnce(ok(battleView({ cursor: 1 })));
    await Promise.all([battle.step(), battle.step()]);
    expect(battle.view?.cursor).toBe(1);
  });

  it("deletes the session when forgotten, even if the server refuses", async () => {
    calls.DELETE.mockReset();
    calls.DELETE.mockResolvedValue(refused("Another project is open", 409));
    battle.forget();
    expect(battle.view).toBeNull();
    expect(calls.DELETE).toHaveBeenCalledTimes(1);
    await Promise.resolve();
    expect(battle.error).toBeNull();
  });

  it("does nothing without a battle", async () => {
    battle.forget();
    await battle.step();
    expect(calls.POST).not.toHaveBeenCalled();
  });
});

describe("preview and statistics", () => {
  const command = { type: "end_turn", unit: "knight", facing: null } as const;

  beforeEach(async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView()));
    await battle.start(setup);
    calls.POST.mockReset();
  });

  it("asks what a command would do, and changes nothing", async () => {
    const preview = { events: [], units: battleView().state.units };
    calls.POST.mockResolvedValue(ok(preview));
    expect(await battle.preview(command)).toEqual(preview);
    expect(calls.POST).toHaveBeenCalledWith(
      "/api/battles/{battle_id}/preview",
      {
        params: { path: { battle_id: "b1" }, query: { project: "/test" } },
        body: { command },
      },
    );
    expect(battle.view?.cursor).toBe(0);
  });

  it("does not wait for the calls in the queue, and does not queue behind them", async () => {
    const slow = deferred<unknown>();
    calls.POST.mockReturnValueOnce(slow.promise);
    const stepping = battle.step();
    await Promise.resolve();
    await Promise.resolve();
    calls.POST.mockResolvedValueOnce(ok({ events: [], units: [] }));
    expect(await battle.preview(command)).toEqual({ events: [], units: [] });
    expect(battle.busy).toBe(true);
    slow.resolve(ok(battleView({ cursor: 1 })));
    await stepping;
  });

  it("answers nothing, and keeps the error as it was, when the server refuses", async () => {
    calls.POST.mockResolvedValue(refused("It is not the unit's turn"));
    expect(await battle.preview(command)).toBeUndefined();
    expect(battle.error).toBeNull();
  });

  it("answers nothing when the battle was forgotten meanwhile", async () => {
    const answer = deferred<unknown>();
    calls.POST.mockReturnValue(answer.promise);
    const asking = battle.preview(command);
    battle.forget();
    answer.resolve(ok({ events: [], units: [] }));
    expect(await asking).toBeUndefined();
  });

  it("breaks down the statistics of a unit", async () => {
    const stats = [
      { name: "defence", base: 5, parts: [], unlimited: 5, value: 5 },
    ];
    calls.GET.mockResolvedValue(ok(stats));
    expect(await battle.stats("knight")).toEqual(stats);
    expect(calls.GET).toHaveBeenCalledWith(
      "/api/battles/{battle_id}/units/{unit_id}/stats",
      {
        params: {
          path: { battle_id: "b1", unit_id: "knight" },
          query: { project: "/test" },
        },
      },
    );
  });

  it("answers nothing without a battle", async () => {
    battle.forget();
    expect(await battle.preview(command)).toBeUndefined();
    expect(await battle.stats("knight")).toBeUndefined();
    expect(calls.POST).not.toHaveBeenCalled();
  });
});

describe("loadControllers", () => {
  it("lists the controllers of the server", async () => {
    calls.GET.mockResolvedValue(ok(["basic"]));
    await battle.loadControllers();
    expect(calls.GET).toHaveBeenCalledWith("/api/controllers");
    expect(battle.controllers).toEqual(["basic"]);
  });

  it("says why it could not", async () => {
    calls.GET.mockResolvedValue(refused("Broken", 500));
    await battle.loadControllers();
    expect(battle.error).toBeInstanceOf(ApiError);
  });
});

/** A battle of controllers at a point of its history, as `step` answers it. */
const after = (
  cursor: number,
  over: Partial<ReturnType<typeof battleView>> = {},
) => battleView({ cursor, total: cursor, due: "controller", ...over });

const steps = () =>
  calls.POST.mock.calls.filter(([url]) => String(url).endsWith("/step"));

describe("automatic play", () => {
  beforeEach(async () => {
    vi.useFakeTimers();
    calls.POST.mockResolvedValueOnce(ok(after(0)));
    await battle.start(setup);
  });
  afterEach(() => {
    battle.forget();
    vi.useRealTimers();
  });

  it("steps, waits as long as the speed says, and steps again", async () => {
    calls.POST.mockImplementation(() =>
      Promise.resolve(ok(after((battle.view?.cursor ?? 0) + 1))),
    );
    battle.play();
    expect(battle.running).toBe(true);
    await vi.advanceTimersByTimeAsync(0);
    expect(steps()).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(599);
    expect(steps()).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(1);
    expect(steps()).toHaveLength(2);
    battle.speed = "fast";
    await vi.advanceTimersByTimeAsync(600);
    expect(steps()).toHaveLength(3);
    await vi.advanceTimersByTimeAsync(200);
    expect(steps()).toHaveLength(4);
  });

  it("stops stepping when it is paused", async () => {
    calls.POST.mockImplementation(() =>
      Promise.resolve(ok(after((battle.view?.cursor ?? 0) + 1))),
    );
    battle.play();
    await vi.advanceTimersByTimeAsync(0);
    battle.pause();
    expect(battle.running).toBe(false);
    await vi.advanceTimersByTimeAsync(5000);
    expect(steps()).toHaveLength(1);
  });

  it("stops when the battle is over, and when a manual team has to command", async () => {
    calls.POST.mockResolvedValueOnce(ok(after(1, { due: "over" })));
    battle.play();
    await vi.advanceTimersByTimeAsync(5000);
    expect(steps()).toHaveLength(1);
    expect(battle.running).toBe(false);
    battle.play();
    expect(steps()).toHaveLength(1);
  });

  it("stops when a call fails", async () => {
    calls.POST.mockResolvedValue(refused("Something went wrong", 500));
    battle.play();
    await vi.advanceTimersByTimeAsync(5000);
    expect(steps()).toHaveLength(1);
    expect(battle.running).toBe(false);
    expect(battle.error?.message).toBe("Something went wrong");
  });

  it("waits longer after a command that speaks", async () => {
    const talk = eventView(1, {
      kind: "dialogue",
      data: { id: null, lines: [{ speaker: "Elder", unit: null, text: "Hi" }] },
    });
    calls.POST.mockResolvedValue(
      ok(after(1, { log: [logGroup(null, []), logGroup(0, [talk])] })),
    );
    battle.play();
    await vi.advanceTimersByTimeAsync(1999);
    expect(steps()).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(1);
    expect(steps()).toHaveLength(2);
  });

  it("runs to the end in one call at speed off", async () => {
    battle.speed = "off";
    calls.POST.mockResolvedValueOnce(ok(after(9, { due: "over" })));
    battle.play();
    await vi.advanceTimersByTimeAsync(0);
    expect(calls.POST).toHaveBeenLastCalledWith(
      "/api/battles/{battle_id}/run",
      expect.anything(),
    );
    expect(steps()).toHaveLength(0);
    expect(battle.running).toBe(false);
  });

  it("stops when the user steps, goes to a point or commands", async () => {
    calls.POST.mockImplementation(() => Promise.resolve(ok(after(1))));
    battle.play();
    await battle.goto(0);
    expect(battle.running).toBe(false);
    battle.play();
    await battle.step();
    expect(battle.running).toBe(false);
  });
});

describe("adopt", () => {
  it("holds a view the server made and deletes the battle there was", async () => {
    calls.POST.mockResolvedValue(ok(battleView()));
    await battle.start(setup);
    battle.adopt(battleView({ id: "r1", origin: "Replay a" }));
    expect(battle.view?.id).toBe("r1");
    expect(calls.DELETE).toHaveBeenCalledWith("/api/battles/{battle_id}", {
      params: { path: { battle_id: "b1" }, query: { project: "/test" } },
    });
    calls.POST.mockResolvedValue(ok(battleView({ id: "r1", cursor: 1 })));
    await battle.step();
    expect(calls.POST).toHaveBeenLastCalledWith(
      "/api/battles/{battle_id}/step",
      { params: { path: { battle_id: "r1" }, query: { project: "/test" } } },
    );
    // Not left for the next test to let go.
    battle.forget();
  });
});

describe("restart", () => {
  it("starts the same setup again, and deletes the old battle", async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView()));
    await battle.start(setup);
    calls.POST.mockResolvedValueOnce(ok(battleView({ id: "b2" })));
    await battle.restart();
    expect(calls.POST).toHaveBeenLastCalledWith("/api/battles", {
      params: { query: { project: "/test" } },
      body: setup,
    });
    expect(battle.view?.id).toBe("b2");
    expect(calls.DELETE).toHaveBeenCalledTimes(1);
  });
});

describe("followProject", () => {
  it("asks for the view again only when the project changed since", async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView()));
    await battle.start(setup);
    await battle.followProject();
    expect(calls.GET).not.toHaveBeenCalled();
    project.summary = { ...project.summary!, revision: 2 };
    calls.GET.mockResolvedValueOnce(ok(battleView({ stale: true })));
    await battle.followProject();
    expect(calls.GET).toHaveBeenCalledWith("/api/battles/{battle_id}", {
      params: { path: { battle_id: "b1" }, query: { project: "/test" } },
    });
    expect(battle.view?.stale).toBe(true);
    await battle.followProject();
    expect(calls.GET).toHaveBeenCalledTimes(1);
  });
});

describe("a battle the server no longer has", () => {
  const gone = refused("No such battle", 404);

  it.each([
    ["a command", () => battle.command({ type: "end_turn" } as never)],
    ["a step", () => battle.step()],
    ["a run", () => battle.run()],
    ["a goto", () => battle.goto(0)],
  ])(
    "is noted, not shown as an error, when %s finds it gone",
    async (_, act) => {
      calls.POST.mockResolvedValueOnce(ok(battleView()));
      await battle.start(setup);
      calls.POST.mockResolvedValueOnce(gone);
      await act();
      expect(battle.lost).toBe(true);
      expect(battle.error).toBeNull();
      expect(battle.view?.id).toBe("b1");
    },
  );

  it("is noted when following the project finds it gone", async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView()));
    await battle.start(setup);
    project.summary = { ...project.summary!, revision: 2 };
    calls.GET.mockResolvedValueOnce(gone);
    await battle.followProject();
    expect(battle.lost).toBe(true);
    expect(battle.error).toBeNull();
  });

  it("stays an error when the server refuses for another reason", async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView()));
    await battle.start(setup);
    calls.POST.mockResolvedValueOnce(refused("Not your turn"));
    await battle.step();
    expect(battle.lost).toBe(false);
    expect(battle.error?.message).toBe("Not your turn");
  });

  it("stops automatic play", async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView({ due: "controller" })));
    await battle.start(setup);
    calls.POST.mockResolvedValue(gone);
    battle.play();
    await vi.waitFor(() => expect(battle.lost).toBe(true));
    await vi.waitFor(() => expect(battle.running).toBe(false));
    expect(calls.POST).toHaveBeenCalledTimes(2);
  });

  it("starts again, with the same scenario, seed and controllers", async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView()));
    await battle.start(setup);
    calls.POST.mockResolvedValueOnce(gone);
    await battle.step();
    calls.POST.mockResolvedValueOnce(ok(battleView({ id: "b2" })));
    await battle.restart();
    expect(calls.POST).toHaveBeenLastCalledWith("/api/battles", {
      params: { query: { project: "/test" } },
      body: setup,
    });
    expect(battle.view?.id).toBe("b2");
    expect(battle.lost).toBe(false);
  });

  it("is forgotten with the battle", async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView()));
    await battle.start(setup);
    battle.markLost();
    expect(battle.lost).toBe(true);
    battle.forget();
    expect(battle.lost).toBe(false);
  });
});
