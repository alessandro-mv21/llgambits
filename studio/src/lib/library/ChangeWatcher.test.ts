// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import { PRESENTATION, tabKey, TabsState } from "../state/tabs.svelte";
import ChangeWatcher from "./ChangeWatcher.svelte";

const get = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get },
}));

const summary = (path: string, revision: number) => ({
  name: "P",
  path,
  revision,
  seed: 1,
  team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
  counts: {},
  problems: 0,
});
const entry = (id: string) => ({
  kind: "skills" as const,
  id,
  path: `content/skills/${id}.json`,
  name: null,
  problems: 0,
  playable: null,
  unplayable_reason: null,
});
const ok = (data: unknown) => ({ data, response: new Response(null) });

/** Answers the routes the watcher uses from a server state. */
function serve(server: {
  summary: ReturnType<typeof summary>;
  library: ReturnType<typeof entry>[];
}) {
  get.mockImplementation(async (url: string) => {
    if (url === "/api/project/revision") {
      return ok({
        revision: server.summary.revision,
        path: server.summary.path,
      });
    }
    if (url === "/api/project") return ok(server.summary);
    if (url === "/api/library") return ok(server.library);
    if (url === "/api/problems") return ok([]);
    throw new Error(`unexpected ${url}`);
  });
}

function openProject(path = "/p", revision = 1) {
  project.summary = summary(path, revision);
  project.phase = "workspace";
  project.library = [entry("fireball"), entry("attack")];
  project.libraryLoaded = true;
}

function tabsOf(...ids: string[]) {
  const tabs = new TabsState(null, "/p");
  for (const id of ids) tabs.open({ kind: "skills", id });
  return tabs;
}

beforeEach(() => {
  get.mockReset();
  project.close();
});

describe("ChangeWatcher", () => {
  it("closes the tabs of files that are not in the library, and says so", async () => {
    get.mockRejectedValue(new Error("offline"));
    openProject();
    const tabs = tabsOf("fireball", "gone");
    render(ChangeWatcher, { tabs });
    await waitFor(() =>
      expect(tabs.list.map(tabKey)).toEqual(["skills/fireball"]),
    );
    expect(screen.getByRole("status").textContent).toContain("skill gone");
  });

  it("leaves the presentation tab open: it is no file of the library", async () => {
    get.mockRejectedValue(new Error("offline"));
    openProject();
    const tabs = tabsOf("gone");
    tabs.open(PRESENTATION);
    render(ChangeWatcher, { tabs });
    await waitFor(() =>
      expect(tabs.list.map(tabKey)).toEqual(["presentation"]),
    );
  });

  it("closes nothing while the library is behind the revision", async () => {
    get.mockRejectedValue(new Error("offline"));
    openProject();
    project.libraryBehind = true;
    const tabs = tabsOf("gone");
    render(ChangeWatcher, { tabs });
    await new Promise((r) => setTimeout(r, 20));
    expect(tabs.list).toHaveLength(1);
    project.libraryBehind = false;
    await waitFor(() => expect(tabs.list).toHaveLength(0));
  });

  it("closes nothing before the library has been loaded", async () => {
    get.mockRejectedValue(new Error("offline"));
    openProject();
    project.libraryLoaded = false;
    const tabs = tabsOf("gone");
    render(ChangeWatcher, { tabs });
    await new Promise((r) => setTimeout(r, 20));
    expect(tabs.list).toHaveLength(1);
  });

  it("reloads the library and the problems when the revision changes", async () => {
    openProject("/p", 1);
    const server = {
      summary: summary("/p", 1),
      library: [entry("fireball"), entry("attack")],
    };
    serve(server);
    const tabs = tabsOf("fireball", "attack");
    render(ChangeWatcher, { tabs, interval: 10 });
    await new Promise((r) => setTimeout(r, 40));
    expect(get).not.toHaveBeenCalledWith("/api/library");

    server.summary = summary("/p", 2);
    server.library = [entry("fireball")];
    await waitFor(() => expect(project.summary?.revision).toBe(2));
    expect(project.library.map((e) => e.id)).toEqual(["fireball"]);
    expect(tabs.list.map(tabKey)).toEqual(["skills/fireball"]);
    await waitFor(() =>
      expect(screen.getByRole("status").textContent).toContain(
        "Files changed on disk: reloaded.",
      ),
    );
    expect(screen.getByRole("status").textContent).toContain("skill attack");
  });

  it("lets the note about changes be dismissed", async () => {
    get.mockRejectedValue(new Error("offline"));
    openProject();
    render(ChangeWatcher, { tabs: tabsOf("gone") });
    await waitFor(() =>
      expect(screen.getByRole("status").textContent).toContain("skill gone"),
    );
    await fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(screen.getByRole("status").textContent?.trim()).toBe("");
    expect(screen.queryByRole("button", { name: "Dismiss" })).toBeNull();
  });

  it("keeps the focus in the top bar when the note's button goes away", async () => {
    get.mockRejectedValue(new Error("offline"));
    openProject();
    const bar = document.createElement("header");
    bar.innerHTML = "<button>Name</button>";
    document.body.append(bar);
    render(ChangeWatcher, { target: bar, props: { tabs: tabsOf("gone") } });
    const dismiss = await screen.findByRole("button", { name: "Dismiss" });
    dismiss.focus();
    await fireEvent.click(dismiss);
    expect(document.activeElement).toBe(bar.querySelector("button"));
    bar.remove();
  });

  it("starts over when the server has another project open", async () => {
    openProject("/p", 1);
    serve({ summary: summary("/other", 5), library: [entry("x")] });
    render(ChangeWatcher, { tabs: tabsOf("fireball"), interval: 10 });
    await waitFor(() => expect(project.summary?.path).toBe("/other"));
    await waitFor(() =>
      expect(project.library.map((e) => e.id)).toEqual(["x"]),
    );
  });

  it("starts over for another project with the same revision", async () => {
    openProject("/p", 1);
    serve({ summary: summary("/other", 1), library: [entry("x")] });
    render(ChangeWatcher, { tabs: tabsOf("fireball"), interval: 10 });
    await waitFor(() => expect(project.summary?.path).toBe("/other"));
    await waitFor(() =>
      expect(project.library.map((e) => e.id)).toEqual(["x"]),
    );
  });

  it("restarts the note's timer when it updates again", async () => {
    vi.useFakeTimers();
    try {
      openProject("/p", 1);
      const server = {
        summary: summary("/p", 2),
        library: [entry("fireball"), entry("attack")],
      };
      serve(server);
      render(ChangeWatcher, { tabs: tabsOf(), interval: 1000 });
      await vi.advanceTimersByTimeAsync(1000);
      const note = screen.getByRole("status");
      expect(note.textContent).toContain("reloaded");
      await vi.advanceTimersByTimeAsync(6000);
      server.summary = summary("/p", 3);
      await vi.advanceTimersByTimeAsync(1000);
      // 7 s after the first note, 1 s after the second: still shown.
      await vi.advanceTimersByTimeAsync(2000);
      expect(note.textContent).toContain("reloaded");
      await vi.advanceTimersByTimeAsync(6000);
      expect(note.textContent).toBe("");
    } finally {
      vi.useRealTimers();
    }
  });

  it("does not reload when the revision is the same", async () => {
    openProject("/p", 3);
    serve({ summary: summary("/p", 3), library: [] });
    render(ChangeWatcher, { tabs: tabsOf(), interval: 10 });
    await new Promise((r) => setTimeout(r, 60));
    expect(get).toHaveBeenCalledWith("/api/project/revision");
    expect(get).not.toHaveBeenCalledWith("/api/library");
  });

  it("does not announce a revision the studio took in itself, as after a save", async () => {
    openProject("/p", 1);
    serve({ summary: summary("/p", 2), library: [entry("fireball")] });
    await project.sync(2);
    get.mockClear();
    render(ChangeWatcher, { tabs: tabsOf(), interval: 10 });
    await new Promise((r) => setTimeout(r, 60));
    expect(get).toHaveBeenCalledWith("/api/project/revision");
    expect(get).not.toHaveBeenCalledWith("/api/library");
    expect(screen.getByRole("status").textContent).toBe("");
  });

  it("goes back to the picker when the server has no project open", async () => {
    openProject("/p", 1);
    get.mockResolvedValue({
      error: { error: { message: "No project is open" } },
      response: new Response(null, { status: 409 }),
    });
    render(ChangeWatcher, { tabs: tabsOf("fireball"), interval: 10 });
    await waitFor(() => expect(project.phase).toBe("picker"));
    expect(project.summary).toBeNull();
    expect(project.forgotten).toEqual({ name: "P", path: "/p" });
    // Nothing is reopened on its own.
    expect(get).not.toHaveBeenCalledWith("/api/library");
  });

  it("says that contact was lost after three silent polls, and clears the note", async () => {
    vi.useFakeTimers();
    try {
      openProject("/p", 1);
      let up = false;
      get.mockImplementation(async (url: string) => {
        if (!up) throw new Error("offline");
        if (url === "/api/project/revision") {
          return ok({ revision: 1, path: "/p" });
        }
        throw new Error(`unexpected ${url}`);
      });
      render(ChangeWatcher, { tabs: tabsOf(), interval: 1000 });
      const lostNote = () =>
        screen.getByRole("status").textContent?.includes("Lost contact");
      await vi.advanceTimersByTimeAsync(2000);
      expect(get).toHaveBeenCalledTimes(2);
      expect(lostNote()).toBe(false);
      await vi.advanceTimersByTimeAsync(1000);
      expect(lostNote()).toBe(true);
      expect(project.phase).toBe("workspace");
      up = true;
      await vi.advanceTimersByTimeAsync(1000);
      expect(lostNote()).toBe(false);
    } finally {
      vi.useRealTimers();
    }
  });

  it("does not count answers that are errors as lost contact", async () => {
    openProject("/p", 1);
    get.mockResolvedValue({
      error: { error: { message: "Boom" } },
      response: new Response(null, { status: 500 }),
    });
    render(ChangeWatcher, { tabs: tabsOf(), interval: 10 });
    await new Promise((r) => setTimeout(r, 80));
    expect(get.mock.calls.length).toBeGreaterThan(3);
    expect(document.body.textContent).not.toContain("Lost contact");
  });
});
