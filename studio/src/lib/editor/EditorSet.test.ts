// @vitest-environment jsdom
import { waitFor } from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import { PRESENTATION } from "../state/tabs.svelte";
import { EditorSet } from "./editor.svelte";

const get = vi.hoisted(() => vi.fn());
const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: put },
}));

const ok = (data: unknown) => ({ data, response: new Response(null) });
const view = (hash: string, data: object = { format: 1 }) => ({
  data,
  hash,
  problems: [],
  revision: 1,
});

let editors: EditorSet;

beforeEach(() => {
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
  get.mockReset();
  put.mockReset();
  get.mockImplementation(async (url: string) =>
    ok(url === "/api/presentation" ? view("h1") : []),
  );
  put.mockImplementation(async () => ok({ ...view("h2"), revision: 2 }));
  editors = new EditorSet();
});

afterEach(() => editors.disposeAll());

async function openPresentation() {
  editors.sync([PRESENTATION]);
  const editor = editors.presentation!;
  await waitFor(() => expect(editor.phase).toBe("ready"));
  return editor;
}

describe("the editor of the presentation", () => {
  it("lives as long as its tab, and saves what is pending when the tab goes", async () => {
    const editor = await openPresentation();
    expect(editors.of(PRESENTATION)).toBe(editor);
    editor.setField({ section: "zones", id: "lava" }, "colour", "#112233");
    editors.sync([]);
    expect(editors.presentation).toBeNull();
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data).toEqual({
      format: 1,
      zones: { lava: { colour: "#112233" } },
    });
  });

  it("is one of the editors that are saved, and counted when its edits are stuck", async () => {
    const editor = await openPresentation();
    put.mockResolvedValue({
      error: { error: { message: "The disk is full" } },
      response: new Response(null, { status: 500 }),
    });
    editor.setField({ section: "zones", id: "lava" }, "colour", "#112233");
    await editors.flushAll();
    expect(editors.hasStuck).toBe(true);
    expect(editors.stuck).toEqual([editor]);
    expect(editor.saveError).toBe("The disk is full");
    put.mockResolvedValue(ok({ ...view("h2"), revision: 2 }));
    await editors.flushAll();
    expect(editors.hasStuck).toBe(false);
  });

  it("is told the revision of the project like the others", async () => {
    const editor = await openPresentation();
    get.mockImplementation(async () =>
      ok(view("h9", { format: 1, zones: { ice: { pattern: "dots" } } })),
    );
    editors.onRevision(2);
    await waitFor(() =>
      expect(editor.data).toEqual({
        format: 1,
        zones: { ice: { pattern: "dots" } },
      }),
    );
    expect(editor.note).toBe("The file changed on disk and was reloaded.");
  });
});
