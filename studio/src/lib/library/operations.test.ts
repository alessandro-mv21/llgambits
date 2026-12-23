import { beforeEach, describe, expect, it, vi } from "vitest";
import type { EditorSet } from "../editor/editor.svelte";
import { project } from "../state/project.svelte";
import {
  PRESENTATION,
  tabKey,
  TabsState,
  type Tab,
  type TabRef,
} from "../state/tabs.svelte";
import {
  renamedTabs,
  createContent,
  deleteContent,
  duplicateContent,
  idProblem,
  LibraryOperations,
  listTrash,
  renameContent,
  restoreEntry,
  suggestId,
  usersOf,
} from "./operations.svelte";
import { ApiError } from "../api/client";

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

describe("suggestId", () => {
  // The same cases as `test_new_ids_avoid_taken_ones` in tests/studio: the
  // server decides, this only has to show the same id before it is asked.
  it("mirrors the server's rule", () => {
    expect(suggestId("Fire Bolt!", [])).toBe("fire_bolt");
    expect(suggestId("  --Città d'Oro--  ", [])).toBe("citta_d_oro");
    expect(suggestId("Wave_2", [])).toBe("wave_2");
    expect(suggestId("", [])).toBe("content");
    expect(suggestId("!!!", [])).toBe("content");
    expect(suggestId("Fire", ["fire"])).toBe("fire_2");
    expect(suggestId("Fire", ["fire", "fire_2", "fire_4"])).toBe("fire_3");
    const long = suggestId("x".repeat(300), []);
    expect(long).toBe("x".repeat(56));
    expect(suggestId("x".repeat(300), [long]).length).toBeLessThanOrEqual(64);
  });
});

describe("idProblem", () => {
  it("says in words why an id cannot be used", () => {
    expect(idProblem("fire_bolt", "skills", ["attack"])).toBeNull();
    expect(idProblem("", "skills", [])).toBe("Give it an id.");
    expect(idProblem("Fire Bolt", "skills", [])).toBe(
      "Use lowercase letters, digits and underscores.",
    );
    expect(idProblem("attack", "skills", ["attack"])).toBe(
      "A skill with this id exists already.",
    );
  });

  it("allows 64 characters, as the server does, and not 65", () => {
    expect(idProblem("a".repeat(64), "skills", [])).toBeNull();
    expect(idProblem("a".repeat(65), "skills", [])).toBe(
      "Use at most 64 characters.",
    );
  });
});

describe("usersOf", () => {
  it("reads the users from the details of a refused delete", () => {
    const error = new ApiError(409, {
      message: "Fire is used by 2 contents",
      details: "skills/fireball\nunits/goblin",
    });
    expect(usersOf(error)).toEqual([
      { kind: "skills", id: "fireball" },
      { kind: "units", id: "goblin" },
    ]);
    expect(usersOf(new ApiError(409, { message: "x" }))).toEqual([]);
  });
});

describe("renamedTabs", () => {
  it("gives a tab to each definition and to the presentation when it changes", () => {
    const files = [
      { path: "content/skills/a.json", kind: "skills" as const, id: "a" },
    ];
    expect(renamedTabs({ files, presentation: true })).toEqual([
      { kind: "skills", id: "a" },
      { kind: "presentation" },
    ]);
    expect(renamedTabs({ files, presentation: false })).toEqual([
      { kind: "skills", id: "a" },
    ]);
  });
});

describe("the calls", () => {
  beforeEach(() => {
    for (const call of Object.values(calls)) call.mockReset();
    project.close();
    project.summary = {
      name: "P",
      path: "/p",
      revision: 1,
      seed: 1,
      team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
      counts: {},
      problems: 0,
    };
    calls.GET.mockImplementation(async () => ok([]));
  });

  it("create sends the project and the id, and takes in the revision", async () => {
    calls.POST.mockResolvedValue(
      ok({ kind: "skills", id: "bolt", revision: 4 }),
    );
    const view = await createContent("skills", "Bolt", "bolt");
    expect(calls.POST).toHaveBeenCalledWith("/api/content/{kind}", {
      params: { path: { kind: "skills" } },
      body: { project: "/p", name: "Bolt", id: "bolt" },
    });
    expect(view.id).toBe("bolt");
    expect(project.summary?.revision).toBe(4);
  });

  it("duplicate, delete and restore take in the revision", async () => {
    calls.POST.mockResolvedValue(
      ok({ kind: "skills", id: "a_copy", revision: 5 }),
    );
    await duplicateContent({ kind: "skills", id: "a" });
    expect(calls.POST).toHaveBeenLastCalledWith(
      "/api/content/{kind}/{content_id}/duplicate",
      {
        params: { path: { kind: "skills", content_id: "a" } },
        body: { project: "/p" },
      },
    );
    calls.DELETE.mockResolvedValue(ok({ entry: "a--1.json", revision: 6 }));
    expect(await deleteContent({ kind: "skills", id: "a" })).toEqual({
      entry: "a--1.json",
      revision: 6,
    });
    expect(project.summary?.revision).toBe(6);
    calls.POST.mockResolvedValue(ok({ kind: "skills", id: "a", revision: 7 }));
    await restoreEntry("a--1.json");
    expect(calls.POST).toHaveBeenLastCalledWith("/api/trash/{entry}/restore", {
      params: { path: { entry: "a--1.json" } },
      body: { project: "/p" },
    });
    expect(project.summary?.revision).toBe(7);
  });

  it("a rename that is only checked leaves the revision alone", async () => {
    const plan = {
      files: [],
      presentation: false,
      unreadable: [],
      unreadable_presentation: false,
      revision: 1,
    };
    calls.POST.mockResolvedValue(ok(plan));
    expect(await renameContent({ kind: "skills", id: "a" }, "b", false)).toBe(
      plan,
    );
    expect(calls.POST).toHaveBeenCalledWith(
      "/api/content/{kind}/{content_id}/rename",
      {
        params: { path: { kind: "skills", content_id: "a" } },
        body: { project: "/p", new_id: "b", apply: false },
      },
    );
    expect(calls.GET).not.toHaveBeenCalled();
    calls.POST.mockResolvedValue(ok({ ...plan, revision: 3 }));
    await renameContent({ kind: "skills", id: "a" }, "b", true);
    expect(project.summary?.revision).toBe(3);
  });

  it("lists the trash", async () => {
    const trash = [
      {
        entry: "a--1.json",
        kind: "skills",
        id: "a",
        name: null,
        deleted_at: "2026-12-16T10:00:00Z",
      },
    ];
    calls.GET.mockResolvedValue(ok(trash));
    expect(await listTrash()).toBe(trash);
    expect(calls.GET).toHaveBeenCalledWith("/api/trash");
  });

  it("refuses to call without an open project", async () => {
    project.close();
    await expect(createContent("skills", "Bolt", "bolt")).rejects.toThrow(
      "No project is open.",
    );
    expect(calls.POST).not.toHaveBeenCalled();
  });
});

/** What `LibraryOperations` asks of an editor. */
function fakeEditor(ref: Tab, state: "saved" | "error" = "saved") {
  const editor = {
    ref,
    key: tabKey(ref),
    saved: state === "saved",
    saveError: state === "error" ? "the disk is full" : null,
    flush: vi.fn(async () => {}),
    expectRewrite: vi.fn(),
    cancelRewrite: vi.fn(),
  };
  return editor;
}

describe("the operations of the workspace", () => {
  const fireball = { kind: "skills", id: "fireball" };
  const attack = { kind: "skills", id: "attack" };
  const goblin = { kind: "units", id: "goblin" };
  const file = (ref: TabRef) => ({ ...ref, path: `content/${ref.id}.json` });
  let open: ReturnType<typeof fakeEditor>[];
  let ops: LibraryOperations;

  beforeEach(() => {
    for (const call of Object.values(calls)) call.mockReset();
    project.close();
    project.summary = {
      name: "P",
      path: "/p",
      revision: 1,
      seed: 1,
      team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
      counts: {},
      problems: 0,
    };
    project.library = [
      { ...file(fireball), name: "Fireball" },
      { ...file(attack), name: null },
    ] as typeof project.library;
    calls.GET.mockImplementation(async () => ok([]));
    open = [];
    const editors = {
      of: (tab: Tab) => open.find((editor) => editor.key === tabKey(tab)),
    } as unknown as EditorSet;
    ops = new LibraryOperations(new TabsState(null, "/p"), editors);
  });

  it("saves the editors of the definition and of the files it rewrites first, then renames", async () => {
    open = [fakeEditor(fireball), fakeEditor(attack), fakeEditor(goblin)];
    const order: string[] = [];
    for (const editor of open) {
      editor.flush.mockImplementation(async () => {
        order.push(`flush ${editor.key}`);
      });
    }
    calls.POST.mockImplementation(async () => {
      order.push("rename");
      return ok({
        files: [file(attack)],
        presentation: false,
        unreadable: [],
        unreadable_presentation: false,
        revision: 2,
      });
    });
    await ops.applyRename(fireball, "bolt", [attack]);
    expect(order.slice(0, 2).sort()).toEqual([
      "flush skills/attack",
      "flush skills/fireball",
    ]);
    expect(order[2]).toBe("rename");
    // The editor of a file that is not rewritten is left alone.
    expect(open[2].flush).not.toHaveBeenCalled();
    expect(open[1].expectRewrite).toHaveBeenCalledOnce();
    expect(open[1].cancelRewrite).not.toHaveBeenCalled();
    expect(ops.message?.text).toBe("Renamed Fireball to bolt.");
  });

  it("saves the presentation's editor too when the rename rewrites presentation.json, and expects the rewrite", async () => {
    open = [fakeEditor(fireball), fakeEditor(PRESENTATION)];
    calls.POST.mockResolvedValue(
      ok({
        files: [],
        presentation: true,
        unreadable: [],
        unreadable_presentation: false,
        revision: 2,
      }),
    );
    await ops.applyRename(fireball, "bolt", [PRESENTATION]);
    expect(open[1].flush).toHaveBeenCalledOnce();
    expect(open[1].expectRewrite).toHaveBeenCalledOnce();
    expect(open[1].cancelRewrite).not.toHaveBeenCalled();
  });

  it("names the presentation when its editor stays unsaved", async () => {
    open = [fakeEditor(fireball), fakeEditor(PRESENTATION, "error")];
    await expect(
      ops.applyRename(fireball, "bolt", [PRESENTATION]),
    ).rejects.toThrow(
      "The open editor of the presentation (the disk is full) has changes that are not saved. Settle that first.",
    );
    expect(calls.POST).not.toHaveBeenCalled();
  });

  it("refuses, naming the editors, when one stays unsaved", async () => {
    open = [fakeEditor(fireball), fakeEditor(attack, "error")];
    await expect(ops.applyRename(fireball, "bolt", [attack])).rejects.toThrow(
      "The open editor of attack (the disk is full) has changes that are not saved. Settle that first.",
    );
    expect(calls.POST).not.toHaveBeenCalled();
    expect(open[1].expectRewrite).not.toHaveBeenCalled();
    open[0].saved = false;
    open[0].saveError = "the file changed on disk";
    await expect(ops.applyRename(fireball, "bolt", [attack])).rejects.toThrow(
      "The open editors of Fireball (the file changed on disk), attack (the disk is full) have changes that are not saved. Settle that first.",
    );
  });

  it("ends a restored name with one period, or none after a mark", async () => {
    for (const [name, text] of [
      ["Spark Bolt!", "Restored skill Spark Bolt!"],
      ["Fireball", "Restored skill Fireball."],
    ]) {
      calls.POST.mockResolvedValue(
        ok({ kind: "skills", id: "a", revision: 2 }),
      );
      await ops.restore("a--1.json", name);
      expect(ops.message?.text).toBe(text);
    }
  });

  it("does not expect a rewrite after a rename that failed, or of a file it did not touch", async () => {
    open = [fakeEditor(attack), fakeEditor(goblin)];
    calls.POST.mockResolvedValue({
      error: { error: { message: "A skill named bolt exists" } },
      response: new Response(null, { status: 409 }),
    });
    await expect(
      ops.applyRename(fireball, "bolt", [attack, goblin]),
    ).rejects.toThrow("A skill named bolt exists");
    expect(open[0].cancelRewrite).toHaveBeenCalledOnce();
    expect(open[1].cancelRewrite).toHaveBeenCalledOnce();

    open = [fakeEditor(attack), fakeEditor(goblin)];
    calls.POST.mockResolvedValue(
      ok({
        files: [file(attack)],
        presentation: false,
        unreadable: [],
        unreadable_presentation: false,
        revision: 2,
      }),
    );
    await ops.applyRename(fireball, "bolt", [attack, goblin]);
    expect(open[0].cancelRewrite).not.toHaveBeenCalled();
    expect(open[1].cancelRewrite).toHaveBeenCalledOnce();
  });
});
