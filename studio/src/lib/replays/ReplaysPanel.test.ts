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
import { battleView } from "../play/battle.fixture";
import { battle } from "../play/battle.svelte";
import { project } from "../state/project.svelte";
import ReplaysPanel from "./ReplaysPanel.svelte";

const calls = vi.hoisted(() => ({
  GET: vi.fn(),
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
const info = (name: string, over: object = {}) => ({
  name,
  scenario: "close_quarters",
  scenario_name: "Close quarters",
  seed: 7,
  commands: 12,
  outcome: { result: "victory", reason: "objective", turns: 5, objectives: [] },
  problem: null,
  ...over,
});
const same = { status: "same", index: null, reason: null, message: null };
const diverges = {
  status: "diverges",
  index: 3,
  reason: "events",
  message: null,
};
const broken = { ...info("bad"), scenario: null, seed: null };

beforeEach(() => {
  battle.forget();
  vi.resetAllMocks();
  calls.DELETE.mockResolvedValue(ok(undefined));
  calls.GET.mockResolvedValue(
    ok([
      info("good"),
      {
        ...broken,
        scenario_name: null,
        commands: null,
        outcome: null,
        problem: "bad.json is not valid JSON",
      },
    ]),
  );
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

const rowOf = async (name: string) =>
  (await screen.findByText(name)).closest("tr") as HTMLElement;

describe("ReplaysPanel", () => {
  it("lists the replays, and says what is wrong with a file that is not one", async () => {
    render(ReplaysPanel, { onchanges: vi.fn() });
    const good = await rowOf("good");
    expect(good.textContent).toContain("Close quarters");
    expect(good.textContent).toContain("7");
    expect(good.textContent).toContain("12");
    expect(good.textContent).toContain("Victory");
    const bad = await rowOf("bad");
    expect(bad.textContent).toContain("bad.json is not valid JSON");
    expect(within(bad).queryByRole("button", { name: "Open bad" })).toBeNull();
  });

  it("says when there are none", async () => {
    calls.GET.mockResolvedValue(ok([]));
    render(ReplaysPanel, { onchanges: vi.fn() });
    expect(await screen.findByText(/No replays yet/)).toBeTruthy();
  });

  it("checks all of them, with the own and the current content in two columns", async () => {
    render(ReplaysPanel, { onchanges: vi.fn() });
    await rowOf("good");
    calls.POST.mockResolvedValue(
      ok([
        { name: "good", own: same, current: diverges },
        {
          name: "bad",
          own: { ...same, status: "error", message: "bad.json is broken" },
          current: { ...same, status: "error", message: "bad.json is broken" },
        },
      ]),
    );
    await fireEvent.click(screen.getByRole("button", { name: "Check all" }));
    expect(calls.POST).toHaveBeenCalledWith("/api/replays/check", {
      params: { query: { project: "/test" } },
    });
    expect(
      screen.getByRole("columnheader", { name: "Own content" }),
    ).toBeTruthy();
    expect(
      screen.getByRole("columnheader", { name: "Current content" }),
    ).toBeTruthy();
    const good = await rowOf("good");
    await waitFor(() => {
      const cells = within(good).getAllByRole("cell");
      expect(cells.some((c) => c.textContent?.trim() === "Same")).toBe(true);
      expect(
        cells.some((c) =>
          c.textContent?.includes("Diverges at command 4 (events differ)"),
        ),
      ).toBe(true);
    });
  });

  it("checks one replay, and offers replay with changes where the current content diverges", async () => {
    const onchanges = vi.fn();
    render(ReplaysPanel, { onchanges });
    await rowOf("good");
    calls.POST.mockResolvedValue(ok({ own: same, current: diverges }));
    await fireEvent.click(screen.getByRole("button", { name: "Check good" }));
    expect(calls.POST).toHaveBeenCalledWith("/api/replays/{name}/check", {
      params: { path: { name: "good" }, query: { project: "/test" } },
    });
    await fireEvent.click(
      await screen.findByRole("button", { name: "Replay with changes" }),
    );
    expect(onchanges).toHaveBeenCalledWith({ replay: "good" });
  });

  it("drops a check that answers after an edit made the checks old", async () => {
    render(ReplaysPanel, { onchanges: vi.fn() });
    await rowOf("good");
    const answers: ((value: unknown) => void)[] = [];
    calls.POST.mockImplementation(
      () => new Promise((resolve) => answers.push(resolve)),
    );
    await fireEvent.click(screen.getByRole("button", { name: "Check all" }));
    await fireEvent.click(screen.getByRole("button", { name: "Check good" }));
    project.summary = { ...project.summary!, revision: 2 };
    await waitFor(() => expect(calls.GET).toHaveBeenCalledTimes(2));
    expect(answers).toHaveLength(2);
    answers[0]!(ok([{ name: "good", own: same, current: same }]));
    answers[1]!(ok({ own: same, current: same }));
    await new Promise((resolve) => setTimeout(resolve, 20));
    const good = await rowOf("good");
    expect(
      within(good)
        .getAllByRole("cell")
        .some((c) => c.textContent?.trim() === "Same"),
    ).toBe(false);
    expect(
      screen
        .getByRole("button", { name: "Check all" })
        .getAttribute("aria-disabled"),
    ).not.toBe("true");
  });

  it("opens a replay as the battle of Play", async () => {
    const onplay = vi.fn();
    render(ReplaysPanel, { onchanges: vi.fn(), onplay });
    await rowOf("good");
    calls.POST.mockResolvedValue(
      ok(battleView({ id: "r1", origin: "Replay good" })),
    );
    await fireEvent.click(screen.getByRole("button", { name: "Open good" }));
    await waitFor(() => expect(onplay).toHaveBeenCalledTimes(1));
    expect(battle.view?.origin).toBe("Replay good");
  });

  it("deletes after a confirmation, and lists again", async () => {
    render(ReplaysPanel, { onchanges: vi.fn() });
    await rowOf("good");
    await fireEvent.click(screen.getByRole("button", { name: "Delete good" }));
    expect(calls.DELETE).not.toHaveBeenCalled();
    calls.GET.mockResolvedValue(ok([]));
    await fireEvent.click(
      await screen.findByRole("button", { name: "Delete" }),
    );
    await waitFor(() =>
      expect(calls.DELETE).toHaveBeenCalledWith("/api/replays/{name}", {
        params: { path: { name: "good" }, query: { project: "/test" } },
      }),
    );
    expect(await screen.findByText(/No replays yet/)).toBeTruthy();
  });

  it("says why a call failed", async () => {
    render(ReplaysPanel, { onchanges: vi.fn() });
    await rowOf("good");
    calls.POST.mockResolvedValue({
      error: { error: { message: "Replay good is gone" } },
      response: new Response(null, { status: 404 }),
    });
    await fireEvent.click(screen.getByRole("button", { name: "Check good" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Replay good is gone",
    );
  });
});
