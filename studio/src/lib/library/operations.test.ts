import { beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import {
  createContent,
  deleteContent,
  duplicateContent,
  idProblem,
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

describe("the calls", () => {
  beforeEach(() => {
    for (const call of Object.values(calls)) call.mockReset();
    project.close();
    project.summary = {
      name: "P",
      path: "/p",
      revision: 1,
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
    const plan = { files: [], unreadable: [], revision: 1 };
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
