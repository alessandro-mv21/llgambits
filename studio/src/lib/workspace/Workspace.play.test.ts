// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { battleView } from "../play/battle.fixture";
import { battle } from "../play/battle.svelte";
import { presentation } from "../presentation/presentation.svelte";
import { project } from "../state/project.svelte";
import Workspace from "./Workspace.svelte";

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
});
