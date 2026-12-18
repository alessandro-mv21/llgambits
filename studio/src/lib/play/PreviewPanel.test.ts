// @vitest-environment jsdom
import { render, screen } from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import { battleView } from "./battle.fixture";
import { battle, type BattleCommand, type Preview } from "./battle.svelte";
import PreviewPanel from "./PreviewPanel.svelte";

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

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => (resolve = r));
  return { promise, resolve };
}

const strike = (aim: [number, number]): BattleCommand => ({
  type: "skill",
  unit: "knight",
  skill: "strike",
  aim,
});

/** What striking the goblin does: it loses 7 hit points, with the chances read. */
function striking(): Preview {
  const units = structuredClone(battleView().state.units);
  units[1].hp = 5;
  return {
    units,
    events: [
      {
        n: 1,
        kind: "hit_incoming",
        text: "Iron Knight hits Goblin with Strike",
        cause: "knight",
        subject: "goblin",
        reaction: null,
        log_only: false,
        data: {},
        hit: {
          source: "knight",
          target: "goblin",
          skill: "strike",
          direction: "back",
          critical: false,
          element: "physical",
          crit_chance: 5,
          dodge_chance: 20,
        },
      },
    ],
  };
}

beforeEach(async () => {
  vi.useFakeTimers();
  vi.resetAllMocks();
  calls.DELETE.mockResolvedValue(ok(undefined));
  battle.forget();
  project.summary = {
    name: "Test",
    path: "/test",
    revision: 1,
    seed: 1,
    team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
    counts: {},
    problems: 0,
  };
  calls.POST.mockResolvedValueOnce(ok(battleView()));
  await battle.start({
    scenario: "close_quarters",
    seed: 7,
    controllers: { player: "manual", opponent: "basic" },
  });
  calls.POST.mockReset();
});

afterEach(() => {
  vi.useRealTimers();
});

const view = () => battle.view!;
const props = (command: BattleCommand | null, recipients = []) => ({
  view: view(),
  command,
  recipients,
});

describe("PreviewPanel", () => {
  it("asks for nothing, and says how to get a preview, while no command is hovered", async () => {
    render(PreviewPanel, props(null));
    await vi.advanceTimersByTimeAsync(500);
    expect(calls.POST).not.toHaveBeenCalled();
    expect(screen.getByRole("heading", { name: "Preview" })).toBeTruthy();
    expect(screen.getByText(/hover an aim/i)).toBeTruthy();
  });

  it("waits for the pointer to rest before it asks", async () => {
    calls.POST.mockResolvedValue(ok(striking()));
    render(PreviewPanel, props(strike([3, 1])));
    await vi.advanceTimersByTimeAsync(100);
    expect(calls.POST).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(60);
    expect(calls.POST).toHaveBeenCalledOnce();
    expect(calls.POST.mock.calls[0][0]).toBe(
      "/api/battles/{battle_id}/preview",
    );
  });

  it("asks once for a pointer that moves over several aims in a row", async () => {
    calls.POST.mockResolvedValue(ok(striking()));
    const { rerender } = render(PreviewPanel, props(strike([1, 1])));
    await vi.advanceTimersByTimeAsync(100);
    await rerender(props(strike([2, 1])));
    await vi.advanceTimersByTimeAsync(100);
    await rerender(props(strike([3, 1])));
    await vi.advanceTimersByTimeAsync(200);
    expect(calls.POST).toHaveBeenCalledOnce();
    expect(calls.POST.mock.calls[0][1].body.command).toEqual(strike([3, 1]));
  });

  it("shows the hit points each unit would have, and the chances of each hit", async () => {
    calls.POST.mockResolvedValue(ok(striking()));
    render(PreviewPanel, props(strike([3, 1])));
    await vi.advanceTimersByTimeAsync(200);
    expect(screen.getByText("Goblin 12 → 5 HP (-7)")).toBeTruthy();
    expect(
      screen.getByText("Iron Knight hits Goblin with Strike"),
    ).toBeTruthy();
    expect(screen.getByText("20% dodge, 5% crit")).toBeTruthy();
    expect(screen.queryByText(/Iron Knight 40/)).toBeNull();
  });

  it("says when nothing would change", async () => {
    calls.POST.mockResolvedValue(ok({ events: [], units: view().state.units }));
    render(PreviewPanel, props(strike([1, 1])));
    await vi.advanceTimersByTimeAsync(200);
    expect(screen.getByText("No change in hit points.")).toBeTruthy();
  });

  it("drops the answer for a command that is no longer hovered", async () => {
    const late = deferred<unknown>();
    calls.POST.mockReturnValueOnce(late.promise);
    const { rerender } = render(PreviewPanel, props(strike([3, 1])));
    await vi.advanceTimersByTimeAsync(200);
    await rerender(props(strike([1, 1])));
    late.resolve(ok(striking()));
    await vi.advanceTimersByTimeAsync(10);
    expect(screen.queryByText("20% dodge, 5% crit")).toBeNull();
    expect(screen.queryByText("Goblin 12 → 5 HP (-7)")).toBeNull();
  });

  it("clears the preview when the command is no longer hovered", async () => {
    calls.POST.mockResolvedValue(ok(striking()));
    const { rerender } = render(PreviewPanel, props(strike([3, 1])));
    await vi.advanceTimersByTimeAsync(200);
    await rerender(props(null));
    expect(screen.queryByText("20% dodge, 5% crit")).toBeNull();
  });

  it("names the recipients, and where each is hit from", () => {
    render(
      PreviewPanel,
      props(strike([3, 1]), [{ unit: "goblin", direction: "back" }] as never),
    );
    expect(screen.getByText("Goblin (back)")).toBeTruthy();
  });

  it("names a recipient without a direction on its own", () => {
    render(
      PreviewPanel,
      props(strike([3, 1]), [{ unit: "goblin", direction: null }] as never),
    );
    expect(screen.getByText("Goblin")).toBeTruthy();
  });
});
