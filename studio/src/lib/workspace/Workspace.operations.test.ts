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
import Workspace from "./Workspace.svelte";

const calls = vi.hoisted(() => ({
  GET: vi.fn(),
  PUT: vi.fn(),
  POST: vi.fn(),
  DELETE: vi.fn(),
}));
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: calls,
}));

// jsdom lacks what the layout and the dialogs use.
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

interface Doc {
  format: number;
  id: string;
  max_distance: number;
  effects: unknown[];
  note?: string;
}

/** A tiny stand-in for the studio server: skills, a trash, a revision. */
const server = {
  skills: {} as Record<string, { doc: Doc; version: number }>,
  trash: [] as {
    entry: string;
    kind: string;
    id: string;
    name: null;
    deleted_at: string;
  }[],
  revision: 1,
  usedBy: [] as { kind: string; id: string }[],
};

const skill = (id: string): Doc => ({
  format: 2,
  id,
  max_distance: 4,
  effects: [{ effect: { type: "damage", power: 10 } }],
});

const ok = (data: unknown) => ({ data, response: new Response(null) });
const refused = (status: number, message: string) => ({
  error: { error: { message } },
  response: new Response(null, { status }),
});

const entryOf = (id: string) => ({
  kind: "skills" as const,
  id,
  path: `content/skills/${id}.json`,
  name: null,
  problems: 0,
  playable: null,
  unplayable_reason: null,
});

function viewOf(id: string) {
  const { doc, version } = server.skills[id];
  return {
    kind: "skills",
    id,
    path: `content/skills/${id}.json`,
    text: "",
    hash: `${id}-${version}`,
    data: doc,
    summary: "Does things.",
    sentences: { "effects[0]": "Damage" },
    problems: [],
    uses: [],
    used_by: server.usedBy,
    revision: server.revision,
  };
}

function serve() {
  calls.GET.mockImplementation(
    async (
      url: string,
      init?: { params?: { path?: { content_id?: string } } },
    ) => {
      if (url === "/api/project/revision") {
        return ok({ revision: server.revision, path: "/test" });
      }
      if (url === "/api/presentation") {
        return ok({
          data: { format: 1 },
          hash: "h",
          problems: [],
          revision: 1,
        });
      }
      if (url === "/api/assets") return ok([]);
      if (url === "/api/library") {
        return ok(Object.keys(server.skills).map(entryOf));
      }
      if (url === "/api/problems") return ok([]);
      if (url === "/api/trash") return ok(server.trash);
      const id = init?.params?.path?.content_id ?? "";
      return id in server.skills
        ? ok(viewOf(id))
        : refused(404, `No skill named ${id}`);
    },
  );
  calls.PUT.mockImplementation(
    async (
      _url: string,
      init: { params: { path: { content_id: string } }; body: { data: Doc } },
    ) => {
      const id = init.params.path.content_id;
      if (!(id in server.skills)) return refused(404, `No skill named ${id}`);
      server.skills[id].doc = init.body.data;
      server.skills[id].version += 1;
      server.revision += 1;
      return ok(viewOf(id));
    },
  );
  calls.POST.mockImplementation(
    async (
      url: string,
      init: {
        params?: { path?: { content_id?: string; entry?: string } };
        body: { name?: string; id?: string; new_id?: string; apply?: boolean };
      },
    ) => {
      const id = init.params?.path?.content_id ?? "";
      if (url === "/api/content/{kind}") {
        const made = init.body.id!;
        server.skills[made] = { doc: skill(made), version: 1 };
        server.revision += 1;
        return ok(viewOf(made));
      }
      if (url.endsWith("/rename")) {
        const to = init.body.new_id!;
        if (init.body.apply) {
          server.skills[to] = { doc: skill(to), version: 1 };
          delete server.skills[id];
          // Another file refers to the old id, and is rewritten.
          for (const other of Object.values(server.skills)) {
            if (other.doc.id === to) continue;
            other.doc = { ...other.doc, max_distance: 9 };
            other.version += 1;
          }
          server.revision += 1;
        }
        return ok({
          files: [
            {
              path: "content/skills/attack.json",
              kind: "skills",
              id: "attack",
            },
          ],
          presentation: false,
          unreadable: [],
          unreadable_presentation: false,
          revision: server.revision,
        });
      }
      // Restore.
      const entry = init.params!.path!.entry!;
      const [back] = server.trash.splice(
        server.trash.findIndex((item) => item.entry === entry),
        1,
      );
      server.skills[back.id] = { doc: skill(back.id), version: 1 };
      server.revision += 1;
      return ok(viewOf(back.id));
    },
  );
  calls.DELETE.mockImplementation(
    async (
      _url: string,
      init: { params: { path: { content_id: string } } },
    ) => {
      const id = init.params.path.content_id;
      delete server.skills[id];
      server.trash.unshift({
        entry: `${id}--1.json`,
        kind: "skills",
        id,
        name: null,
        deleted_at: "2026-12-16T10:30:00Z",
      });
      server.revision += 1;
      return ok({ entry: `${id}--1.json`, revision: server.revision });
    },
  );
}

function openWorkspace(open: string[], active: string) {
  sessionStorage.setItem(
    "studio.tabs:/test",
    JSON.stringify({
      tabs: open.map((id) => ({ kind: "skills", id })),
      active: `skills/${active}`,
    }),
  );
  project.summary = { ...summary, revision: server.revision };
  project.library = Object.keys(server.skills).map(entryOf);
  project.libraryLoaded = true;
  // As `App` does: the workspace follows the project's summary.
  render(Workspace, {
    get summary() {
      return project.summary!;
    },
  });
}

beforeEach(() => {
  sessionStorage.clear();
  project.close();
  presentation.forget();
  for (const call of Object.values(calls)) call.mockReset();
  server.skills = {
    fireball: { doc: skill("fireball"), version: 1 },
    attack: { doc: skill("attack"), version: 1 },
  };
  server.trash = [];
  server.revision = 1;
  server.usedBy = [];
  serve();
});
afterEach(cleanup);

const dialog = (name: RegExp | string) => screen.getByRole("dialog", { name });
const tab = (name: RegExp | string) => screen.getByRole("tab", { name });
const treeItem = (name: string) => screen.getByRole("treeitem", { name });

/** Types the new id in the open rename dialog, checks it and renames. */
async function renameTo(newId: string) {
  const box = dialog(/^Rename/);
  await fireEvent.input(within(box).getByLabelText("New id"), {
    target: { value: newId },
  });
  await fireEvent.click(within(box).getByRole("button", { name: "Check" }));
  await within(box).findByText("content/skills/attack.json");
  await fireEvent.click(within(box).getByRole("button", { name: "Rename" }));
}

describe("renaming from the workspace", () => {
  it("opens on F2 in the tree, and the tab follows the new id", async () => {
    openWorkspace(["fireball"], "fireball");
    await waitFor(() =>
      expect(calls.GET).toHaveBeenCalledWith(
        "/api/content/{kind}/{content_id}",
        expect.anything(),
      ),
    );
    treeItem("fireball").focus();
    await fireEvent.keyDown(treeItem("fireball"), { key: "F2" });
    await renameTo("bolt");
    await waitFor(() => expect(tab(/bolt/)).toBeTruthy());
    expect(screen.queryByRole("tab", { name: /fireball/ })).toBeNull();
    // The library catches up; the tab is not mistaken for a vanished file.
    await waitFor(() =>
      expect(screen.getByRole("treeitem", { name: "bolt" })).toBeTruthy(),
    );
    expect(tab(/bolt/)).toBeTruthy();
    // The editor starts again on the new id, which is where saves go now.
    await waitFor(() =>
      expect(calls.GET).toHaveBeenCalledWith(
        "/api/content/{kind}/{content_id}",
        { params: { path: { kind: "skills", content_id: "bolt" } } },
      ),
    );
    expect(await screen.findByText(/Renamed fireball to bolt/)).toBeTruthy();
    expect(project.summary?.revision).toBe(server.revision);
  });

  it("saves the pending edit first, so that no save goes to the old id", async () => {
    openWorkspace(["fireball"], "fireball");
    const properties = await screen.findByRole("complementary", {
      name: "Properties",
    });
    const max = (await within(properties).findByLabelText(
      "Max distance",
    )) as HTMLInputElement;
    await fireEvent.input(max, { target: { value: "7" } });
    // The editor's own Rename button.
    await fireEvent.click(screen.getByRole("button", { name: "Rename" }));
    await renameTo("bolt");
    await waitFor(() => expect(tab(/bolt/)).toBeTruthy());
    const rename = calls.POST.mock.invocationCallOrder.at(-1)!;
    expect(calls.PUT).toHaveBeenCalledOnce();
    expect(calls.PUT.mock.invocationCallOrder[0]).toBeLessThan(rename);
    expect(calls.PUT.mock.calls[0][1].body.data.max_distance).toBe(7);
    // Nothing more goes to the old id, even after the editor is closed.
    await new Promise((resolve) => setTimeout(resolve, 600));
    expect(calls.PUT).toHaveBeenCalledOnce();
  });

  it("reloads the other open editors that the rename rewrote, with a new history", async () => {
    openWorkspace(["fireball", "attack"], "fireball");
    await screen.findByRole("complementary", { name: "Properties" });
    treeItem("fireball").focus();
    await fireEvent.keyDown(treeItem("fireball"), { key: "F2" });
    await renameTo("bolt");
    await waitFor(() => expect(tab(/bolt/)).toBeTruthy());
    await fireEvent.click(tab(/attack/));
    expect(
      await screen.findByText("The file changed on disk and was reloaded."),
    ).toBeTruthy();
    const properties = screen.getByRole("complementary", {
      name: "Properties",
    });
    const max = within(properties).getByLabelText(
      "Max distance",
    ) as HTMLInputElement;
    await waitFor(() => expect(max.value).toBe("9"));
    // The rewrite is not an edit: undoing it would write the old id back.
    await fireEvent.keyDown(max, { key: "z", ctrlKey: true });
    expect(max.value).toBe("9");
    await new Promise((resolve) => setTimeout(resolve, 600));
    expect(calls.PUT).not.toHaveBeenCalled();
  });

  it("refuses to rename while an editor of a file it rewrites cannot save", async () => {
    openWorkspace(["fireball", "attack"], "attack");
    const properties = await screen.findByRole("complementary", {
      name: "Properties",
    });
    const max = (await within(properties).findByLabelText(
      "Max distance",
    )) as HTMLInputElement;
    calls.PUT.mockResolvedValue(refused(500, "The disk is full"));
    await fireEvent.input(max, { target: { value: "7" } });
    await screen.findByText(/disk is full/i);
    treeItem("fireball").focus();
    await fireEvent.keyDown(treeItem("fireball"), { key: "F2" });
    await renameTo("bolt");
    const alert = await within(dialog(/^Rename/)).findByRole("alert");
    expect(alert.textContent).toContain("The open editor of attack");
    expect(alert.textContent).toContain("disk is full");
    // Only the check was made: nothing was renamed.
    expect(
      calls.POST.mock.calls.filter(([, init]) => init.body.apply),
    ).toHaveLength(0);
    expect(tab(/fireball/)).toBeTruthy();
  });
});

describe("creating and duplicating", () => {
  it("creates from the New button of a kind and opens the editor", async () => {
    openWorkspace([], "none");
    await fireEvent.click(screen.getByRole("button", { name: "New skill" }));
    const box = dialog("New skill");
    await fireEvent.input(within(box).getByLabelText("Name"), {
      target: { value: "Bolt" },
    });
    await fireEvent.click(within(box).getByRole("button", { name: "Create" }));
    await waitFor(() => expect(tab(/bolt/)).toBeTruthy());
    expect(calls.POST).toHaveBeenCalledWith(
      "/api/content/{kind}",
      expect.objectContaining({
        body: { project: "/test", name: "Bolt", id: "bolt" },
      }),
    );
    // The library catches up without closing the new tab.
    await waitFor(() => expect(treeItem("bolt")).toBeTruthy());
    expect(tab(/bolt/)).toBeTruthy();
  });

  it("offers the operations in the command palette", async () => {
    openWorkspace([], "none");
    await fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const search = screen.getByRole("combobox");
    await fireEvent.input(search, { target: { value: "new skill" } });
    await fireEvent.keyDown(search, { key: "Enter" });
    expect(dialog("New skill")).toBeTruthy();
  });
});

describe("deleting and the trash", () => {
  it("closes the tab, and Undo restores the definition without reopening it", async () => {
    openWorkspace(["fireball", "attack"], "fireball");
    treeItem("fireball").focus();
    await fireEvent.keyDown(treeItem("fireball"), { key: "Delete" });
    const box = dialog(/^Delete/);
    await fireEvent.click(
      await within(box).findByRole("button", { name: "Delete" }),
    );
    await waitFor(() =>
      expect(screen.queryByRole("tab", { name: /fireball/ })).toBeNull(),
    );
    expect(tab(/attack/)).toBeTruthy();
    expect(
      await screen.findByText("Moved skill fireball to the trash."),
    ).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    await screen.findByText("Restored skill fireball.");
    expect(calls.POST).toHaveBeenLastCalledWith("/api/trash/{entry}/restore", {
      params: { path: { entry: "fireball--1.json" } },
      body: { project: "/test" },
    });
    await waitFor(() => expect(treeItem("fireball")).toBeTruthy());
    expect(screen.queryByRole("tab", { name: /fireball/ })).toBeNull();
  });

  it("shows the users of a used definition, and offers no delete", async () => {
    server.usedBy = [{ kind: "skills", id: "attack" }];
    openWorkspace([], "none");
    treeItem("fireball").focus();
    await fireEvent.keyDown(treeItem("fireball"), { key: "Delete" });
    const box = dialog(/^Delete/);
    await within(box).findByText(/is used by 1 content/);
    expect(within(box).queryByRole("button", { name: "Delete" })).toBeNull();
    expect(calls.DELETE).not.toHaveBeenCalled();
  });

  it("restores from the Trash tab", async () => {
    server.trash = [
      {
        entry: "old--1.json",
        kind: "skills",
        id: "old",
        name: null,
        deleted_at: "2026-12-16T10:30:00Z",
      },
    ];
    openWorkspace([], "none");
    await fireEvent.click(tab("Trash"));
    await fireEvent.click(
      await screen.findByRole("button", { name: "Restore old" }),
    );
    await waitFor(() =>
      expect(calls.POST).toHaveBeenCalledWith("/api/trash/{entry}/restore", {
        params: { path: { entry: "old--1.json" } },
        body: { project: "/test" },
      }),
    );
    await screen.findByText("Restored skill old.");
    // The panel and the library follow.
    await waitFor(() => expect(treeItem("old")).toBeTruthy());
    expect(await screen.findByText("The trash is empty.")).toBeTruthy();
  });

  it("says in words why a restore was refused", async () => {
    server.trash = [
      {
        entry: "old--1.json",
        kind: "skills",
        id: "old",
        name: null,
        deleted_at: "2026-12-16T10:30:00Z",
      },
    ];
    openWorkspace([], "none");
    calls.POST.mockResolvedValue(
      refused(409, "A skill named old exists: rename it first"),
    );
    await fireEvent.click(tab("Trash"));
    await fireEvent.click(
      await screen.findByRole("button", { name: "Restore old" }),
    );
    expect((await screen.findByRole("alert")).textContent).toContain(
      "rename it first",
    );
  });
});
