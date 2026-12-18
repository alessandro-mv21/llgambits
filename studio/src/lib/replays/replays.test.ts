import { beforeEach, describe, expect, it, vi } from "vitest";
import { battleView } from "../play/battle.fixture";
import { battle } from "../play/battle.svelte";
import { project } from "../state/project.svelte";
import {
  changesOf,
  checkReplay,
  checkText,
  defaultReplayName,
  discardChanges,
  keepPlaying,
  openReplay,
  saveReplay,
  type Changes,
} from "./replays";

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

describe("checkText", () => {
  it("tells each outcome of a check", () => {
    const check = (over: object) => ({
      status: "diverges" as const,
      index: 3,
      reason: "events" as const,
      message: null,
      ...over,
    });
    expect(
      checkText(check({ status: "same", index: null, reason: null })),
    ).toBe("Same");
    expect(checkText(check({ index: null, reason: null }))).toBe(
      "At the start",
    );
    expect(checkText(check({}))).toBe("Diverges at command 4 (events differ)");
    expect(
      checkText(check({ reason: "refused", message: "Out of range" })),
    ).toBe("Diverges at command 4 (refused: Out of range)");
    expect(
      checkText(
        check({ status: "error", index: null, reason: null, message: "Gone" }),
      ),
    ).toBe("Gone");
  });
});

describe("the calls", () => {
  it("names a replay after its scenario and seed", () => {
    expect(defaultReplayName("close_quarters", 7)).toBe("close_quarters_7");
  });

  it("saves a battle under a name, replacing only when told to", async () => {
    calls.PUT.mockResolvedValue(ok({ name: "a" }));
    await saveReplay("b1", "a", true);
    expect(calls.PUT).toHaveBeenCalledWith("/api/replays/{name}", {
      params: {
        path: { name: "a" },
        query: { project: "/test", replace: true },
      },
      body: { battle: "b1" },
    });
  });

  it("adopts the battle of an opened replay, forgetting the previous one", async () => {
    calls.POST.mockResolvedValueOnce(ok(battleView({ id: "b1" })));
    await battle.start({
      scenario: "close_quarters",
      seed: 1,
      controllers: { player: "manual", opponent: "manual" },
    });
    calls.POST.mockResolvedValueOnce(
      ok(battleView({ id: "r1", origin: "Replay a" })),
    );
    await openReplay("a");
    expect(battle.view?.id).toBe("r1");
    expect(battle.view?.origin).toBe("Replay a");
    expect(calls.DELETE).toHaveBeenCalledWith("/api/battles/{battle_id}", {
      params: { path: { battle_id: "b1" }, query: { project: "/test" } },
    });
  });

  it("names the replay in its checks", async () => {
    const check = { status: "same", index: null, reason: null, message: null };
    calls.POST.mockResolvedValue(ok({ own: check, current: check }));
    expect(await checkReplay("a")).toEqual({
      name: "a",
      own: check,
      current: check,
    });
  });

  it("asks for the changes of a replay and of a battle, to keep or let go", async () => {
    const changes = {
      index: 2,
      refused: null,
      old_events: [],
      new_events: [],
      battle: battleView({ id: "c1" }),
    };
    calls.POST.mockResolvedValue(ok(changes));
    await changesOf({ replay: "a" });
    expect(calls.POST).toHaveBeenLastCalledWith("/api/replays/{name}/changes", {
      params: { path: { name: "a" }, query: { project: "/test" } },
    });
    const answer = (await changesOf({ battle: "b9" })) as Changes;
    expect(calls.POST).toHaveBeenLastCalledWith(
      "/api/battles/{battle_id}/changes",
      { params: { path: { battle_id: "b9" }, query: { project: "/test" } } },
    );
    keepPlaying(answer);
    expect(battle.view?.id).toBe("c1");
    await discardChanges(answer);
    expect(calls.DELETE).toHaveBeenCalledWith("/api/battles/{battle_id}", {
      params: { path: { battle_id: "c1" }, query: { project: "/test" } },
    });
  });
});
