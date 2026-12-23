// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { battleView, eventView } from "../play/battle.fixture";
import { battle } from "../play/battle.svelte";
import { presentation } from "../presentation/presentation.svelte";
import { project } from "../state/project.svelte";
import Workspace from "./Workspace.svelte";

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

// jsdom lacks what the layout and the board use.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};

HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

const summary = {
  name: "Test",
  path: "/test",
  revision: 1,
  seed: 3,
  team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
  counts: {},
  problems: 0,
};

beforeEach(() => {
  battle.forget();
  vi.resetAllMocks();
  calls.GET.mockImplementation((url: string) =>
    Promise.resolve(
      url === "/api/presentation"
        ? ok({ data: { format: 1 }, hash: "h", problems: [], revision: 1 })
        : url === "/api/battles/{battle_id}"
          ? ok(battleView({ stale: true }))
          : ok([]),
    ),
  );
  calls.POST.mockResolvedValue(ok(battleView()));
  calls.DELETE.mockResolvedValue(ok(undefined));
  presentation.forget();
  sessionStorage.clear();
  project.summary = summary;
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
});

const press = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));

// The Play screen loads on first entry, so it appears after the click.
const openPlay = async () => {
  await press("Play");
  await screen.findByRole("heading", { name: "New battle" });
};

describe("the Play mode of the workspace", () => {
  it("says so when a part of the studio cannot be loaded", async () => {
    vi.doMock("../play/PlayScreen.svelte", () => {
      throw new Error("chunk gone");
    });
    vi.doMock("../batch/BatchPanel.svelte", () => {
      throw new Error("chunk gone");
    });
    try {
      render(Workspace, { summary });
      await fireEvent.click(screen.getByRole("tab", { name: "Batch" }));
      expect(
        await screen.findByText(/The Batch panel could not be loaded/),
      ).toBeTruthy();
      await press("Play");
      expect(
        await screen.findByText(/The Play screen could not be loaded/),
      ).toBeTruthy();
      expect(screen.queryByText("Loading…")).toBeNull();
    } finally {
      vi.doUnmock("../play/PlayScreen.svelte");
      vi.doUnmock("../batch/BatchPanel.svelte");
    }
  });

  it("swaps the editing panels for the setup of a battle, and back", async () => {
    render(Workspace, { summary });
    expect(screen.getByRole("tree", { name: "Library" })).toBeTruthy();
    await openPlay();
    expect(screen.getByRole("heading", { name: "New battle" })).toBeTruthy();
    expect(screen.queryByRole("tree", { name: "Library" })).toBeNull();
    await press("Design");
    expect(screen.getByRole("tree", { name: "Library" })).toBeTruthy();
  });

  it("keeps the battle when it goes to Design and back", async () => {
    render(Workspace, { summary });
    await openPlay();
    await press("Start battle");
    await screen.findByRole("list", { name: "Turn order" });
    await press("Design");
    expect(battle.view?.id).toBe("b1");
    expect(calls.DELETE).not.toHaveBeenCalled();
    await press("Play");
    expect(
      await screen.findByRole("list", { name: "Turn order" }),
    ).toBeTruthy();
    expect(screen.queryByText(/content changed/)).toBeNull();
  });

  it("tells that the content changed meanwhile, and restarts on the new one", async () => {
    render(Workspace, { summary });
    await openPlay();
    await press("Start battle");
    await screen.findByRole("list", { name: "Turn order" });
    await press("Design");
    // An edit saved in Design moves the revision on.
    project.summary = { ...summary, revision: 2 };
    await press("Play");
    await screen.findByText("The content changed since this battle started");
    calls.POST.mockResolvedValueOnce(ok(battleView({ id: "b2" })));
    await press("Restart on the new content");
    await waitFor(() => expect(battle.view?.id).toBe("b2"));
    expect(calls.DELETE).toHaveBeenCalledWith("/api/battles/{battle_id}", {
      params: { path: { battle_id: "b1" }, query: { project: "/test" } },
    });
    expect(
      screen.queryByText("The content changed since this battle started"),
    ).toBeNull();
  });

  it("deletes the battle when the project closes or another one opens", async () => {
    const { unmount } = render(Workspace, { summary });
    await openPlay();
    await press("Start battle");
    await screen.findByRole("list", { name: "Turn order" });
    // App ends the workspace of a closed or replaced project, as this does.
    unmount();
    await waitFor(() => expect(calls.DELETE).toHaveBeenCalledTimes(1));
    expect(battle.view).toBeNull();
  });

  it("takes the palette's editing actions back to Design, where they show", async () => {
    render(Workspace, { summary });
    await press("Play");
    await fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const box = await screen.findByRole("combobox", {
      name: "Type a command or a name",
    });
    await fireEvent.input(box, { target: { value: "Edit presentation" } });
    await fireEvent.keyDown(box, { key: "Enter" });
    expect(screen.queryByRole("heading", { name: "New battle" })).toBeNull();
    expect(screen.getByRole("tab", { name: "Presentation" })).toBeTruthy();
  });

  it("leaves the tabs alone when Alt+W is pressed in Play", async () => {
    sessionStorage.setItem(
      "studio.tabs:/test",
      JSON.stringify({
        tabs: [{ kind: "skills", id: "fireball" }],
        active: "skills/fireball",
      }),
    );
    render(Workspace, { summary });
    await press("Play");
    await fireEvent.keyDown(document.body, { code: "KeyW", altKey: true });
    await press("Design");
    expect(screen.getAllByRole("tab", { name: /fireball/i })).toHaveLength(1);
  });

  it("has the Problems, Replays, Batch and Trash tabs in Design and the Log, Replays and Batch tabs in Play", async () => {
    render(Workspace, { summary });
    const names = () =>
      screen.getAllByRole("tab").map((tab) => tab.textContent?.trim());
    expect(names().slice(-4)).toEqual([
      "Problems (0)",
      "Replays",
      "Batch",
      "Trash",
    ]);
    await openPlay();
    await press("Start battle");
    await screen.findByRole("list", { name: "Turn order" });
    expect(names()).toEqual(["Log", "Replays", "Batch"]);
  });

  it("opens a replay of the Replays tab in Play, with its origin", async () => {
    const replay = {
      name: "a",
      scenario: "close_quarters",
      scenario_name: "Close quarters",
      seed: 3,
      commands: 4,
      outcome: null,
      problem: null,
    };
    calls.GET.mockImplementation((url: string) =>
      Promise.resolve(
        url === "/api/replays"
          ? ok([replay])
          : url === "/api/presentation"
            ? ok({ data: { format: 1 }, hash: "h", problems: [], revision: 1 })
            : ok([]),
      ),
    );
    render(Workspace, { summary });
    await fireEvent.click(screen.getByRole("tab", { name: "Replays" }));
    calls.POST.mockResolvedValue(
      ok(battleView({ id: "r1", origin: "Replay a" })),
    );
    await fireEvent.click(
      await screen.findByRole("button", { name: "Open a" }),
    );
    expect(await screen.findByText(/Replay a/)).toBeTruthy();
    expect(screen.queryByRole("tree", { name: "Library" })).toBeNull();
    expect(battle.view?.id).toBe("r1");
  });

  it("replays the stale battle with the changes, and keeps playing on the new battle", async () => {
    render(Workspace, { summary });
    await openPlay();
    await press("Start battle");
    await screen.findByRole("list", { name: "Turn order" });
    await press("Design");
    project.summary = { ...summary, revision: 2 };
    await press("Play");
    await screen.findByText("The content changed since this battle started");
    calls.POST.mockResolvedValue(
      ok({
        index: 1,
        refused: null,
        old_events: [eventView(3, { text: "Old hit" })],
        new_events: [eventView(3, { text: "New hit" })],
        battle: battleView({ id: "c1", origin: "Battle b1, with changes" }),
      }),
    );
    await press("Replay with changes");
    expect(await screen.findByText("Old hit")).toBeTruthy();
    expect(screen.getByText("New hit")).toBeTruthy();
    expect(calls.POST).toHaveBeenLastCalledWith(
      "/api/battles/{battle_id}/changes",
      { params: { path: { battle_id: "b1" }, query: { project: "/test" } } },
    );
    await press("Keep playing");
    await waitFor(() => expect(battle.view?.id).toBe("c1"));
    expect(screen.queryByText("Old hit")).toBeNull();
    expect(screen.getByText(/Battle b1, with changes/)).toBeTruthy();
  });

  it("takes the battle of a replay's changes to Play when kept from Design", async () => {
    const replay = {
      name: "a",
      scenario: "close_quarters",
      scenario_name: "Close quarters",
      seed: 3,
      commands: 4,
      outcome: null,
      problem: null,
    };
    calls.GET.mockImplementation((url: string) =>
      Promise.resolve(
        url === "/api/replays"
          ? ok([replay])
          : url === "/api/presentation"
            ? ok({ data: { format: 1 }, hash: "h", problems: [], revision: 1 })
            : ok([]),
      ),
    );
    render(Workspace, { summary });
    await fireEvent.click(screen.getByRole("tab", { name: "Replays" }));
    calls.POST.mockResolvedValueOnce(
      ok([
        {
          name: "a",
          own: { status: "same", index: null, reason: null, message: null },
          current: {
            status: "diverges",
            index: 1,
            reason: "events",
            message: null,
          },
        },
      ]),
    );
    await fireEvent.click(
      await screen.findByRole("button", { name: "Check all" }),
    );
    calls.POST.mockResolvedValue(
      ok({
        index: 1,
        refused: null,
        old_events: [],
        new_events: [],
        battle: battleView({ id: "c2" }),
      }),
    );
    await fireEvent.click(
      await screen.findByRole("button", { name: "Replay with changes" }),
    );
    await fireEvent.click(
      await screen.findByRole("button", { name: "Keep playing" }),
    );
    await waitFor(() => expect(battle.view?.id).toBe("c2"));
    expect(screen.queryByRole("tree", { name: "Library" })).toBeNull();
  });
});
