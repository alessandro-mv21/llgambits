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
import { project, type LibraryEntry } from "../state/project.svelte";
import { batch, type BatchView } from "./batch.svelte";
import BatchPanel from "./BatchPanel.svelte";

const calls = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
  DELETE: vi.fn(),
}));
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: calls,
}));

/** A stand-in for the browser's EventSource that the test feeds by hand. */
class FakeSource {
  static all: FakeSource[] = [];
  closed = false;
  onerror: (() => void) | null = null;
  #listeners = new Map<string, (event: MessageEvent<string>) => void>();
  constructor(readonly url: string) {
    FakeSource.all.push(this);
  }
  addEventListener(name: string, listener: (event: MessageEvent) => void) {
    this.#listeners.set(name, listener);
  }
  close() {
    this.closed = true;
  }
  emit(name: string, data: unknown) {
    this.#listeners.get(name)?.({ data: JSON.stringify(data) } as MessageEvent);
  }
}
const source = () => FakeSource.all[FakeSource.all.length - 1] as FakeSource;

const ok = (data: unknown) => ({ data, response: new Response(null) });

function scenario(id: string, extra: Partial<LibraryEntry> = {}): LibraryEntry {
  return {
    kind: "scenarios",
    id,
    path: `content/scenarios/${id}.json`,
    name: null,
    problems: 0,
    playable: true,
    unplayable_reason: null,
    ...extra,
  };
}

function view(over: Partial<BatchView> = {}): BatchView {
  return {
    id: "b1",
    scenario: "duel",
    seeds: { first: 5, count: 4 },
    controllers: { player: "basic", opponent: "basic" },
    done: 4,
    total: 4,
    running: false,
    cancelled: false,
    error: null,
    summary: {
      names: { hero: "Hero", wolf: "Wolf" },
      results: { victory: 75, draw: 0, defeat: 25, interrupted: 0 },
      turns: { mean: 5.5, counts: { 4: 1, 5: 1, 7: 2 } },
      damage_dealt: { hero: 12.5, wolf: 4 },
      damage_taken: { hero: 4, wolf: 12.5 },
      damage_by_skill: { strike: 14.5, other: 2 },
      kos: { wolf: 0.75 },
      objectives: { defeat_all: 3 },
    },
    battles: [
      { seed: 5, result: "victory", reason: "objective", turns: 4 },
      { seed: 6, result: "defeat", reason: "turn_limit", turns: 7 },
    ],
    ...over,
  };
}

beforeEach(() => {
  vi.resetAllMocks();
  FakeSource.all = [];
  vi.stubGlobal("EventSource", FakeSource);
  batch.forget();
  battle.forget();
  battle.controllers = [];
  calls.GET.mockImplementation(async (path: string) =>
    path === "/api/controllers" ? ok(["basic"]) : ok(view()),
  );
  calls.POST.mockResolvedValue(ok({ id: "b1" }));
  calls.DELETE.mockResolvedValue(ok(view({ running: false, cancelled: true })));
  project.summary = {
    name: "Test",
    path: "/test",
    revision: 1,
    seed: 5,
    team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
    counts: {},
    problems: 0,
  };
  project.library = [
    scenario("broken", {
      name: "Broken",
      playable: false,
      unplayable_reason: "content/skills/fireball.json: power must be positive",
    }),
    scenario("duel", { name: "Duel" }),
  ];
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function run() {
  await screen.findAllByRole("option", { name: "basic" });
  await fireEvent.click(screen.getByRole("button", { name: "Run batch" }));
  await waitFor(() => expect(FakeSource.all.length).toBe(1));
}

describe("BatchPanel", () => {
  it("offers only playable scenarios and registered controllers, never manual", async () => {
    render(BatchPanel, {});
    const scenarios = screen.getByRole("combobox", { name: "Scenario" });
    expect(within(scenarios).getAllByRole("option")).toHaveLength(1);
    expect(
      within(scenarios).getByRole("option", { name: "Duel" }),
    ).toBeTruthy();
    expect(screen.getByText(/Broken cannot be played/)).toBeTruthy();
    await screen.findAllByRole("option", { name: "basic" });
    expect(screen.queryByRole("option", { name: /manual/i })).toBeNull();
    expect(screen.getByText(/Today only/).textContent).toContain(
      "Results are only as good as the controllers. Today only basic exists, and it is minimal.",
    );
  });

  it("refuses a count outside 1 to 1000", async () => {
    render(BatchPanel, {});
    await screen.findAllByRole("option", { name: "basic" });
    await fireEvent.input(screen.getByLabelText("Battles"), {
      target: { value: "1001" },
    });
    expect(screen.getAllByText(/from 1 to 1000/).length).toBeGreaterThan(0);
    expect(
      screen
        .getByRole("button", { name: "Run batch" })
        .getAttribute("aria-disabled"),
    ).toBe("true");
  });

  it("starts the batch and follows its stream: progress moves the bar", async () => {
    render(BatchPanel, {});
    await run();
    expect(calls.POST).toHaveBeenCalledWith("/api/batches", {
      params: { query: { project: "/test" } },
      body: {
        scenario: "duel",
        seeds: { first: 5, count: 100 },
        controllers: { player: "basic", opponent: "basic" },
      },
    });
    expect(source().url).toBe("/api/batches/b1/events?project=%2Ftest");
    source().emit("progress", { done: 30, total: 100 });
    const bar = await screen.findByRole("progressbar");
    await waitFor(() => expect(bar.getAttribute("value")).toBe("30"));
    expect(screen.getByText("30 of 100 battles")).toBeTruthy();
  });

  it("loads the results when the batch finishes, and closes the stream", async () => {
    render(BatchPanel, {});
    await run();
    source().emit("progress", { done: 4, total: 4 });
    source().emit("finished", { cancelled: false });
    expect(await screen.findByText("Mean 5.5 turns per battle")).toBeTruthy();
    expect(source().closed).toBe(true);
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(screen.getByText("Victory 75%")).toBeTruthy();
    expect(
      screen.getByRole("img", { name: /Battles by number of turns/ }),
    ).toBeTruthy();
    const hero = screen.getByRole("cell", { name: "Hero" }).closest("tr")!;
    expect(
      within(hero)
        .getAllByRole("cell")
        .map((cell) => cell.textContent),
    ).toEqual(["Hero", "12.5", "4", "0"]);
    expect(screen.getByRole("cell", { name: "strike" })).toBeTruthy();
    expect(screen.getByRole("cell", { name: "3 of 4" })).toBeTruthy();
    const link = screen.getByRole("link", { name: "Export JSON" });
    expect(link.getAttribute("href")).toBe(
      "/api/batches/b1/export?project=%2Ftest",
    );
  });

  it("cancels with DELETE, closes the stream and keeps what finished", async () => {
    render(BatchPanel, {});
    await run();
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(calls.DELETE).toHaveBeenCalledWith("/api/batches/{batch_id}", {
      params: { path: { batch_id: "b1" }, query: { project: "/test" } },
    });
    expect(source().closed).toBe(true);
    expect(await screen.findByText(/was cancelled after 4 of 4/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
  });

  it("follows the batch again when the cancelling is refused", async () => {
    calls.DELETE.mockResolvedValue({
      error: { error: { message: "Gone" } },
      response: new Response(null, { status: 500 }),
    });
    render(BatchPanel, {});
    await run();
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(await screen.findByText("Gone")).toBeTruthy();
    expect(FakeSource.all).toHaveLength(2);
    expect(source().closed).toBe(false);
    source().emit("progress", { done: 12, total: 100 });
    expect(await screen.findByText("12 of 100 battles")).toBeTruthy();
  });

  it("keeps the last setup in the form while the batch runs, across tabs", async () => {
    project.library = [
      scenario("duel", { name: "Duel" }),
      scenario("siege", { name: "Siege" }),
    ];
    const first = render(BatchPanel, {});
    await screen.findAllByRole("option", { name: "basic" });
    await fireEvent.change(screen.getByRole("combobox", { name: "Scenario" }), {
      target: { value: "siege" },
    });
    await fireEvent.input(screen.getByLabelText("Battles"), {
      target: { value: "5" },
    });
    await fireEvent.input(screen.getByLabelText("First seed"), {
      target: { value: "9" },
    });
    await fireEvent.click(screen.getByRole("button", { name: "Run batch" }));
    await waitFor(() => expect(FakeSource.all.length).toBe(1));
    first.unmount();
    render(BatchPanel, {});
    expect(
      (screen.getByRole("combobox", { name: "Scenario" }) as HTMLSelectElement)
        .value,
    ).toBe("siege");
    expect((screen.getByLabelText("Battles") as HTMLInputElement).value).toBe(
      "5",
    );
    expect(
      (screen.getByLabelText("First seed") as HTMLInputElement).value,
    ).toBe("9");
  });

  it("draws the turns of a wide range in a bounded number of bars", async () => {
    calls.GET.mockImplementation(async (path: string) =>
      path === "/api/controllers"
        ? ok(["basic"])
        : ok(
            view({
              summary: {
                ...view().summary,
                turns: { mean: 300, counts: { 10: 7, 11: 2, 1000: 3 } },
              },
            }),
          ),
    );
    render(BatchPanel, {});
    await run();
    source().emit("finished", { cancelled: false });
    const chart = await screen.findByRole("img", {
      name: /Battles by number of turns/,
    });
    const bars = chart.querySelectorAll("rect");
    expect(bars.length).toBeLessThanOrEqual(24);
    expect(bars.length).toBeGreaterThan(1);
    expect(Number(chart.getAttribute("width"))).toBeLessThan(500);
    expect(chart.getAttribute("viewBox")).not.toBeNull();
    const text = [...chart.querySelectorAll("title")].map((t) =>
      t.textContent?.replace(/\s+/g, " ").trim(),
    );
    expect(text).toContain("9 battles of 10 to 59 turns");
    expect(text.at(-1)).toMatch(/^3 battles of 960 to 1000 turns$/);
    expect(chart.textContent).toContain("10");
    expect(chart.textContent).toContain("1000");
  });

  it("shows the error of a batch that stopped on a failing battle", async () => {
    calls.GET.mockImplementation(async (path: string) =>
      path === "/api/controllers"
        ? ok(["basic"])
        : ok(view({ cancelled: true, error: "seed 7: boom", done: 2 })),
    );
    render(BatchPanel, {});
    await run();
    source().emit("finished", { cancelled: true });
    expect(
      await screen.findByText(/stopped because a battle failed: seed 7: boom/),
    ).toBeTruthy();
  });

  it("closes the stream when the panel unmounts, and follows it again on return", async () => {
    const first = render(BatchPanel, {});
    await run();
    first.unmount();
    expect(source().closed).toBe(true);
    render(BatchPanel, {});
    expect(FakeSource.all).toHaveLength(2);
    expect(source().closed).toBe(false);
  });

  it("opens a battle in Play as a replay", async () => {
    const onplay = vi.fn();
    const opened = battleView({ id: "opened" });
    render(BatchPanel, { onplay });
    await run();
    source().emit("finished", { cancelled: false });
    calls.POST.mockResolvedValue(ok(opened));
    await fireEvent.click(
      await screen.findByRole("button", { name: "Open seed 6" }),
    );
    expect(calls.POST).toHaveBeenLastCalledWith(
      "/api/batches/{batch_id}/battles/{seed}/open",
      {
        params: {
          path: { batch_id: "b1", seed: 6 },
          query: { project: "/test" },
        },
      },
    );
    await waitFor(() => expect(battle.view?.id).toBe("opened"));
    expect(onplay).toHaveBeenCalled();
  });

  it("shows the reason of a refused start", async () => {
    calls.POST.mockResolvedValue({
      error: { error: { message: "No controller named basic" } },
      response: new Response(null, { status: 422 }),
    });
    render(BatchPanel, {});
    await screen.findAllByRole("option", { name: "basic" });
    await fireEvent.click(screen.getByRole("button", { name: "Run batch" }));
    expect(await screen.findByText("No controller named basic")).toBeTruthy();
    expect(FakeSource.all).toHaveLength(0);
  });

  const gone = {
    error: { error: { message: "No such batch" } },
    response: new Response(null, { status: 404 }),
  };

  it("says the batch is gone when the server forgot it, and keeps the setup", async () => {
    render(BatchPanel, {});
    await run();
    calls.GET.mockImplementation(async (path: string) =>
      path === "/api/controllers" ? ok(["basic"]) : gone,
    );
    source().emit("finished", { cancelled: false });
    expect(
      await screen.findByText("This batch is no longer on the server."),
    ).toBeTruthy();
    expect(screen.queryByText(/No such batch/)).toBeNull();
    expect(batch.setup?.scenario).toBe("duel");
    expect(
      (screen.getByLabelText("First seed") as HTMLInputElement).value,
    ).toBe("5");
    expect(
      (screen.getByRole("button", { name: "Run batch" }) as HTMLButtonElement)
        .disabled,
    ).toBe(false);
  });

  it("says so when a cancel finds the batch gone", async () => {
    render(BatchPanel, {});
    await run();
    calls.DELETE.mockResolvedValue(gone);
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(
      await screen.findByText("This batch is no longer on the server."),
    ).toBeTruthy();
    expect(batch.running).toBe(false);
  });

  it("says so when opening a battle finds the batch gone", async () => {
    render(BatchPanel, {});
    await run();
    source().emit("finished", { cancelled: false });
    const open = await screen.findByRole("button", { name: "Open seed 6" });
    calls.POST.mockResolvedValue(gone);
    calls.GET.mockImplementation(async (path: string) =>
      path === "/api/controllers" ? ok(["basic"]) : gone,
    );
    await fireEvent.click(open);
    expect(
      await screen.findByText("This batch is no longer on the server."),
    ).toBeTruthy();
  });

  it("keeps a seed the batch has no battle for as an error", async () => {
    render(BatchPanel, {});
    await run();
    source().emit("finished", { cancelled: false });
    const open = await screen.findByRole("button", { name: "Open seed 6" });
    calls.POST.mockResolvedValue({
      error: { error: { message: "No finished battle with seed 6" } },
      response: new Response(null, { status: 404 }),
    });
    await fireEvent.click(open);
    expect(
      await screen.findByText("No finished battle with seed 6"),
    ).toBeTruthy();
    expect(
      screen.queryByText("This batch is no longer on the server."),
    ).toBeNull();
  });

  it("shows one error when opening a battle fails and so does re-reading the batch", async () => {
    render(BatchPanel, {});
    await run();
    source().emit("finished", { cancelled: false });
    const open = await screen.findByRole("button", { name: "Open seed 6" });
    calls.POST.mockResolvedValue({
      error: { error: { message: "No finished battle with seed 6" } },
      response: new Response(null, { status: 404 }),
    });
    calls.GET.mockImplementation(async (path: string) =>
      path === "/api/controllers"
        ? ok(["basic"])
        : {
            error: { error: { message: "The server is busy" } },
            response: new Response(null, { status: 500 }),
          },
    );
    await fireEvent.click(open);
    await screen.findByText("The server is busy");
    expect(batch.error?.message).toBe("The server is busy");
    expect(screen.queryByText("No finished battle with seed 6")).toBeNull();
  });

  it("has no export address for a batch the server forgot", async () => {
    render(BatchPanel, {});
    await run();
    expect(batch.exportUrl).toBe("/api/batches/b1/export?project=%2Ftest");
    calls.DELETE.mockResolvedValue(gone);
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await screen.findByText("This batch is no longer on the server.");
    expect(batch.exportUrl).toBeNull();
  });

  it("offers Back to Design when it is given a way", async () => {
    const ondesign = vi.fn();
    render(BatchPanel, { ondesign });
    await run();
    calls.DELETE.mockResolvedValue(gone);
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await fireEvent.click(
      await screen.findByRole("button", { name: "Back to Design" }),
    );
    expect(ondesign).toHaveBeenCalledTimes(1);
  });
});
