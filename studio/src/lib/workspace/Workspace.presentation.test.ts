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
import { presentation } from "../presentation/presentation.svelte";
import { project } from "../state/project.svelte";
import { selection } from "../state/selection.svelte";
import Workspace from "./Workspace.svelte";

const calls = vi.hoisted(() => ({
  GET: vi.fn(),
  PUT: vi.fn(),
  POST: vi.fn(),
}));
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: calls,
}));

// jsdom lacks what the layout, the palette and the dialogs use.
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
  seed: 1,
  team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
  counts: {},
  problems: 0,
};

type Doc = Record<string, unknown>;

const ok = (data: unknown) => ({ data, response: new Response(null) });
const refused = (status: number, message: string) => ({
  error: { error: { message } },
  response: new Response(null, { status }),
});

const entryOf = (kind: string, id: string, name: string) => ({
  kind: kind as "units",
  id,
  path: `content/${kind}/${id}.json`,
  name,
  problems: 0,
  playable: null,
  unplayable_reason: null,
});

/** A stand-in for the studio server: a unit model, a scenario, the presentation. */
const server = {
  revision: 1,
  library: [] as ReturnType<typeof entryOf>[],
  docs: {} as Record<string, Doc>,
  presentation: { data: {} as Doc, hash: "p1" },
  /** Presentation saves fail while this is set. */
  failing: false,
  /** What the server says is wrong with presentation.json. */
  problems: [] as {
    path: string;
    kind: null;
    id: null;
    field: string;
    message: string;
  }[],
  /** What happened to the presentation, in order. */
  log: [] as string[],
};

function reset() {
  server.revision = 1;
  server.library = [
    entryOf("units", "goblin", "Goblin"),
    entryOf("scenarios", "arena", "Arena"),
  ];
  server.docs = {
    "units/goblin": { format: 2, id: "goblin", name: "Goblin" },
    "scenarios/arena": {
      format: 2,
      id: "arena",
      name: "Arena",
      units: [{ id: "pippo", unit: "goblin", team: "player" }],
    },
  };
  server.presentation = { data: { format: 1 }, hash: "p1" };
  server.failing = false;
  server.problems = [];
  server.log = [];
}

const contentView = (kind: string, id: string) => ({
  kind,
  id,
  path: `content/${kind}/${id}.json`,
  text: "",
  hash: `${kind}-${id}-1`,
  data: server.docs[`${kind}/${id}`],
  summary: "A thing.",
  sentences: {},
  problems: [],
  uses: [],
  used_by: [],
  revision: server.revision,
});

const presentationView = () => ({
  data: server.presentation.data,
  hash: server.presentation.hash,
  problems: server.problems,
  revision: server.revision,
});

function serve() {
  calls.GET.mockImplementation(
    async (
      url: string,
      init?: { params?: { path?: { kind?: string; content_id?: string } } },
    ) => {
      if (url === "/api/project/revision") {
        return ok({ revision: server.revision, path: "/test" });
      }
      if (url === "/api/presentation") return ok(presentationView());
      if (url === "/api/assets") return ok([]);
      if (url === "/api/library") return ok(server.library);
      if (url === "/api/problems") return ok(server.problems);
      if (url === "/api/content/scenarios/{scenario_id}/units") {
        return ok({
          units: [
            {
              index: 0,
              id: "pippo",
              name: "Pippo",
              team: "player",
              model: "goblin",
              position: null,
              facing: null,
              values: {},
              sources: {},
              problems: [],
            },
          ],
          reserve: [],
          revision: server.revision,
        });
      }
      const { kind = "", content_id: id = "" } = init?.params?.path ?? {};
      return ok(contentView(kind, id));
    },
  );
  calls.PUT.mockImplementation(
    async (
      url: string,
      init: {
        params: { path: { kind: string; content_id: string } };
        body: Doc & {
          data: Doc;
          name: string;
          seed: number;
          team_colours: Doc;
        };
      },
    ) => {
      if (url === "/api/presentation") {
        if (server.failing) return refused(500, "The disk is full");
        server.log.push("saved presentation");
        server.presentation = {
          data: init.body.data,
          hash: `p${server.log.length + 1}`,
        };
        server.revision += 1;
        return ok(presentationView());
      }
      if (url === "/api/project/settings") {
        server.revision += 1;
        return ok({
          ...summary,
          name: init.body.name,
          seed: init.body.seed,
          team_colours: init.body.team_colours,
          revision: server.revision,
        });
      }
      const { kind, content_id: id } = init.params.path;
      server.docs[`${kind}/${id}`] = init.body.data;
      server.revision += 1;
      return ok(contentView(kind, id));
    },
  );
  calls.POST.mockImplementation(
    async (url: string, init: { body: { new_id: string; apply: boolean } }) => {
      if (!url.endsWith("/rename")) return refused(404, "Not served");
      if (init.body.apply) {
        server.log.push("renamed");
        const to = init.body.new_id;
        server.library = server.library.map((entry) =>
          entry.id === "goblin" ? entryOf("units", to, "Goblin") : entry,
        );
        const units = (server.presentation.data.units ?? {}) as Doc;
        server.presentation = {
          data: {
            ...server.presentation.data,
            units: Object.fromEntries(
              Object.entries(units).map(([key, look]) => [
                key === "goblin" ? to : key,
                look,
              ]),
            ),
          },
          hash: "p-rewritten",
        };
        server.revision += 1;
      }
      return ok({
        files: [],
        presentation: true,
        unreadable: [],
        unreadable_presentation: false,
        revision: server.revision,
      });
    },
  );
}

function openWorkspace(...tabs: { kind: string; id?: string }[]) {
  sessionStorage.setItem(
    "studio.tabs:/test",
    JSON.stringify({
      tabs,
      active:
        tabs.length > 0
          ? tabs[tabs.length - 1].id
            ? `${tabs[tabs.length - 1].kind}/${tabs[tabs.length - 1].id}`
            : tabs[tabs.length - 1].kind
          : null,
    }),
  );
  project.summary = summary;
  project.library = server.library;
  project.libraryLoaded = true;
  // As in `App`, the workspace follows the project's summary.
  render(Workspace, {
    get summary() {
      return project.summary!;
    },
  });
}

const palette = async (command: string) => {
  await fireEvent.keyDown(window, { key: "k", ctrlKey: true });
  const box = await screen.findByRole("combobox", {
    name: "Type a command or a name",
  });
  await fireEvent.input(box, { target: { value: command } });
  await fireEvent.keyDown(box, { key: "Enter" });
};

const row = (name: string) => screen.getByRole("group", { name });
const shape = (name: string) =>
  within(row(name)).getByLabelText("Shape") as HTMLSelectElement;

beforeEach(() => {
  sessionStorage.clear();
  project.close();
  presentation.forget();
  selection.set(null);
  for (const call of Object.values(calls)) call.mockReset();
  reset();
  serve();
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("the presentation tab", () => {
  it("opens from the palette as a tab of its own, and is there when the page is loaded again", async () => {
    openWorkspace();
    await palette("Edit presentation");
    const tab = await screen.findByRole("tab", { name: "Presentation" });
    expect(tab.getAttribute("aria-selected")).toBe("true");
    expect(
      await screen.findByRole("heading", { level: 2, name: "Presentation" }),
    ).toBeTruthy();
    // With nothing of the library picked, Properties has nothing to describe.
    expect(
      within(
        screen.getByRole("complementary", { name: "Properties" }),
      ).getByText(/Pick a definition/),
    ).toBeTruthy();
    expect(
      JSON.parse(sessionStorage.getItem("studio.tabs:/test")!).tabs,
    ).toEqual([{ kind: "presentation" }]);
    cleanup();
    openWorkspace({ kind: "presentation" });
    expect(
      await screen.findByRole("heading", { name: "Presentation" }),
    ).toBeTruthy();
  });

  it("opens from Edit look in a unit model's header, on its row, with the first control focused", async () => {
    openWorkspace({ kind: "units", id: "goblin" });
    await fireEvent.click(
      await screen.findByRole("button", { name: "Edit look" }),
    );
    expect(
      screen
        .getByRole("tab", { name: "Presentation" })
        .getAttribute("aria-selected"),
    ).toBe("true");
    await waitFor(() => expect(document.activeElement).toBe(shape("Goblin")));
  });

  it("opens from Edit look on a scenario's unit, on that unit's row", async () => {
    openWorkspace({ kind: "scenarios", id: "arena" });
    const outline = await screen.findByRole("navigation", {
      name: "Scenario outline",
    });
    await fireEvent.click(
      await within(outline).findByRole("button", { name: /Pippo/ }),
    );
    const values = await screen.findByRole("region", { name: "Unit values" });
    await fireEvent.click(
      within(values).getByRole("button", { name: "Edit look" }),
    );
    await waitFor(() => expect(document.activeElement).toBe(shape("Pippo")));
    expect(within(row("Pippo")).getByText("scenario arena")).toBeTruthy();
  });

  it("is not a definition: closing the project's files in the library leaves it open", async () => {
    openWorkspace({ kind: "presentation" });
    await screen.findByRole("heading", { name: "Presentation" });
    // The change watcher closes tabs of files that are gone; this is no file of the library.
    await new Promise((r) => setTimeout(r, 50));
    expect(screen.getByRole("tab", { name: "Presentation" })).toBeTruthy();
  });
});

describe("edits that cannot be saved", () => {
  async function stuck() {
    openWorkspace({ kind: "presentation" });
    await screen.findByRole("heading", { name: "Presentation" });
    server.failing = true;
    await fireEvent.change(await waitFor(() => shape("Goblin")), {
      target: { value: "square" },
    });
    await screen.findByText(/Not saved: The disk is full/);
  }

  it("keep the tab open when it is closed, and say what they are", async () => {
    await stuck();
    await fireEvent.click(
      screen.getByRole("button", { name: "Close Presentation" }),
    );
    const dialog = await screen.findByRole("dialog", {
      name: "Close Presentation without saving?",
    });
    expect(dialog.textContent).toContain("The disk is full");
    await fireEvent.click(
      within(dialog).getByRole("button", { name: "Keep the tab open" }),
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("tab", { name: "Presentation" })).toBeTruthy();
  });

  it("are saved when the tab is closed, if the disk allows it by then", async () => {
    await stuck();
    server.failing = false;
    await fireEvent.click(
      screen.getByRole("button", { name: "Close Presentation" }),
    );
    await waitFor(() =>
      expect(screen.queryByRole("tab", { name: "Presentation" })).toBeNull(),
    );
    expect((server.presentation.data.units as Doc).goblin).toEqual({
      shape: "square",
    });
  });

  it("are named when the project is closed, and ask the browser before the page is left", async () => {
    await stuck();
    const leave = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(leave);
    expect(leave.defaultPrevented).toBe(true);
    await palette("Close project");
    const dialog = await screen.findByRole("dialog", {
      name: "Close the project without saving?",
    });
    expect(dialog.textContent).toContain("Presentation");
    expect(
      within(dialog).getByRole("button", { name: "Keep the project open" }),
    ).toBeTruthy();
  });
});

describe("renaming a definition whose look is in the presentation", () => {
  it("saves the pending edit first, and the tab takes the rewritten file without a conflict", async () => {
    server.presentation = {
      data: { format: 1, units: { goblin: { shape: "square" } } },
      hash: "p1",
    };
    openWorkspace({ kind: "presentation" });
    await screen.findByRole("heading", { name: "Presentation" });
    await fireEvent.change(await waitFor(() => shape("Goblin")), {
      target: { value: "diamond" },
    });
    await palette("Rename unit model Goblin");
    await fireEvent.input(await screen.findByLabelText("New id"), {
      target: { value: "orc" },
    });
    await fireEvent.click(screen.getByRole("button", { name: "Check" }));
    // The check sees the file as the designer sees it.
    await screen.findByText(/These files refer to it/);
    expect(server.log).toEqual(["saved presentation"]);
    await fireEvent.click(screen.getByRole("button", { name: "Rename" }));
    await waitFor(() => expect(server.log).toContain("renamed"));
    // The editor takes the rewritten file as the file, not as someone's edit.
    await screen.findByText("The file changed on disk and was reloaded.");
    expect(
      screen.queryByText(/changed on disk while you were editing/),
    ).toBeNull();
    expect(document.querySelector('[data-row="units/orc"]')).toBeTruthy();
    // The designer's edit is in the file under the new id, saved once.
    expect(server.presentation.data.units).toEqual({
      orc: { shape: "diamond" },
    });
    expect(server.log).toEqual(["saved presentation", "renamed"]);
    expect(
      (within(row("Goblin")).getByLabelText("Shape") as HTMLSelectElement)
        .value,
    ).toBe("diamond");
  });

  it("is refused while the presentation has edits that cannot be saved", async () => {
    openWorkspace({ kind: "presentation" });
    await screen.findByRole("heading", { name: "Presentation" });
    server.failing = true;
    await fireEvent.change(await waitFor(() => shape("Goblin")), {
      target: { value: "diamond" },
    });
    await screen.findByText(/Not saved: The disk is full/);
    await palette("Rename unit model Goblin");
    await fireEvent.input(await screen.findByLabelText("New id"), {
      target: { value: "orc" },
    });
    await fireEvent.click(screen.getByRole("button", { name: "Check" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "The open editor of the presentation (The disk is full)",
    );
    expect(calls.POST).not.toHaveBeenCalled();
  });
});

describe("the project settings", () => {
  it("open from the project's name in the top bar and from the palette, and change the name there", async () => {
    openWorkspace();
    await fireEvent.click(
      screen.getByRole("button", { name: "Project settings, Test" }),
    );
    const dialog = await screen.findByRole("dialog", {
      name: "Project settings",
    });
    await fireEvent.input(within(dialog).getByLabelText("Name"), {
      target: { value: "Renamed" },
    });
    await fireEvent.click(within(dialog).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("heading", { level: 1 }).textContent).toContain(
      "Renamed",
    );
    await palette("Project settings");
    expect(
      await screen.findByRole("dialog", { name: "Project settings" }),
    ).toBeTruthy();
  });
});

describe("a presentation file that has problems", () => {
  const problem = {
    path: "presentation.json",
    kind: null,
    id: null,
    field: "statuses.burn.colour",
    message: "String should match pattern",
  };

  it("opens its tab from the Problems panel", async () => {
    server.problems = [problem];
    openWorkspace();
    await project.refreshProblems();
    await fireEvent.click(
      await screen.findByRole("button", { name: "presentation.json" }),
    );
    expect(
      (await screen.findByRole("tab", { name: "Presentation" })).getAttribute(
        "aria-selected",
      ),
    ).toBe("true");
    expect(
      await screen.findByRole("button", { name: "Edit anyway" }),
    ).toBeTruthy();
  });

  it("is not written by a rename's check, which saves what the designer left pending", async () => {
    server.problems = [problem];
    openWorkspace({ kind: "presentation" });
    await screen.findByRole("button", { name: "Edit anyway" });
    await palette("Rename unit model Goblin");
    await fireEvent.input(await screen.findByLabelText("New id"), {
      target: { value: "orc" },
    });
    await fireEvent.click(screen.getByRole("button", { name: "Check" }));
    await screen.findByText(/These files refer to it/);
    expect(server.log).toEqual([]);
    expect(calls.PUT).not.toHaveBeenCalled();
  });
});
