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
import { project } from "../state/project.svelte";
import Editor from "./Editor.svelte";
import { EditorState } from "./editor.svelte";
import EditorProperties from "./EditorProperties.svelte";

const get = vi.hoisted(() => vi.fn());
const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: put },
}));

type Doc = Record<string, unknown>;

const doc: Doc = {
  format: 2,
  id: "fireball",
  name: "Fireball",
  max_distance: 4,
  effects: [
    {
      effect: { type: "apply_status", status: "poison", turns: 3 },
      sides: ["enemy"],
    },
    { effect: { type: "apply_status", status: "haste", turns: 2 } },
  ],
};

/** The server's answer for a document: a sentence per effect, as it would write them. */
function viewOf(data: Doc | null, hash: string, extra: Doc = {}) {
  const effects = Array.isArray(data?.effects) ? data.effects : [];
  return {
    kind: "skills",
    id: "fireball",
    path: "content/skills/fireball.json",
    text: JSON.stringify(data),
    hash,
    data,
    summary: "Does things.",
    sentences: Object.fromEntries(
      effects.map((entry: { effect: { status: string } }, i: number) => [
        `effects[${i}]`,
        entry.effect.status === "" ? null : `Apply ${entry.effect.status}`,
      ]),
    ),
    problems: [],
    uses: [],
    used_by: [],
    ...extra,
  };
}

const server = {
  view: viewOf(doc, "h1"),
  revision: 1,
  saves: 0,
  /** A save that is not forced answers 409 while this is set. */
  stale: false,
};

const ok = (data: unknown) => ({ data, response: new Response(null) });

function install() {
  server.view = viewOf(doc, "h1");
  server.revision = 1;
  server.saves = 0;
  server.stale = false;
  get.mockReset();
  put.mockReset();
  get.mockImplementation(async (url: string) =>
    ok(url === "/api/library" || url === "/api/problems" ? [] : server.view),
  );
  put.mockImplementation(
    async (_url: string, init: { body: { data: Doc; force: boolean } }) => {
      if (server.stale && !init.body.force) {
        return {
          error: {
            error: {
              message: "content/skills/fireball.json changed on disk",
              path: "content/skills/fireball.json",
            },
          },
          response: new Response(null, { status: 409 }),
        };
      }
      server.saves += 1;
      server.revision += 1;
      server.view = viewOf(init.body.data, `h${server.saves + 1}`);
      return ok({ ...server.view, revision: server.revision });
    },
  );
}

let editors: EditorState[] = [];

async function open(onopen = vi.fn(), onrename?: () => void) {
  const editor = new EditorState(
    { kind: "skills", id: "fireball" },
    { delay: 20 },
  );
  editors.push(editor);
  await waitFor(() => expect(editor.phase).toBe("ready"));
  render(Editor, { editor, onopen, onrename });
  render(EditorProperties, { editor });
  return editor;
}

const effects = () => screen.getByRole("region", { name: "Effects" });
const sentences = () =>
  within(effects())
    .getAllByRole("button", { name: /^(Apply|Incomplete)/ })
    .map((button) =>
      // What the problem marker adds is checked on its own.
      button.textContent
        ?.replace(/\s+/g, " ")
        .replace(/ ! Problem:.*$/, "")
        .trim(),
    );
const nameInput = () => screen.getByLabelText("Name") as HTMLInputElement;
const saved = () => expect(screen.getByText("Saved")).toBeTruthy();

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
  install();
});

afterEach(async () => {
  cleanup();
  await Promise.all(editors.map((editor) => editor.dispose()));
  editors = [];
});

describe("the editor", () => {
  it("shows the header, the sentences of the entries and the form of the definition", async () => {
    await open();
    expect(
      screen.getByRole("heading", { level: 2, name: "Fireball" }),
    ).toBeTruthy();
    expect(screen.getByText("Does things.")).toBeTruthy();
    expect(sentences()).toEqual(["1 Apply poison", "2 Apply haste"]);
    expect(nameInput().value).toBe("Fireball");
    // The lists are edited entry by entry in the centre, not in this form.
    expect(screen.queryByRole("group", { name: "Effects" })).toBeNull();
    saved();
  });

  it("saves once after the delay, with the whole document, and says Saved", async () => {
    await open();
    await fireEvent.input(nameInput(), { target: { value: "Fireballs" } });
    await fireEvent.input(nameInput(), { target: { value: "Fireball 2" } });
    expect(screen.getByText("Saving…")).toBeTruthy();
    await waitFor(saved);
    expect(put).toHaveBeenCalledOnce();
    expect(put.mock.calls[0][1].body).toEqual({
      project: "/p",
      base_hash: "h1",
      data: { ...doc, name: "Fireball 2" },
      force: false,
    });
    // The next save starts from the hash the server answered with.
    await fireEvent.input(nameInput(), { target: { value: "Fireball 3" } });
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2));
    expect(put.mock.calls[1][1].body.base_hash).toBe("h2");
    // The project knows the revision, so the watcher stays quiet.
    await waitFor(() => expect(project.summary?.revision).toBe(3));
  });

  it("undoes with Ctrl+Z inside a text field, and saves the restored value", async () => {
    await open();
    await fireEvent.input(nameInput(), { target: { value: "Fire" } });
    await fireEvent.input(nameInput(), { target: { value: "Fireb" } });
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    const notPrevented = await fireEvent.keyDown(nameInput(), {
      key: "z",
      ctrlKey: true,
    });
    // The browser's own undo is held back; typing was one step.
    expect(notPrevented).toBe(false);
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2));
    expect(put.mock.calls[1][1].body.data.name).toBe("Fireball");
    await waitFor(saved);
  });

  it("redoes with Ctrl+Shift+Z and with Ctrl+Y, and with Cmd on a Mac", async () => {
    await open();
    await fireEvent.input(nameInput(), { target: { value: "One" } });
    await fireEvent.keyDown(nameInput(), { key: "z", ctrlKey: true });
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
    await fireEvent.keyDown(nameInput(), {
      key: "Z",
      ctrlKey: true,
      shiftKey: true,
    });
    await waitFor(() => expect(nameInput().value).toBe("One"));
    await fireEvent.keyDown(nameInput(), { key: "z", metaKey: true });
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
    await fireEvent.keyDown(nameInput(), { key: "y", ctrlKey: true });
    await waitFor(() => expect(nameInput().value).toBe("One"));
    await waitFor(saved);
  });

  it("moves an entry and its sentence with Alt+Down, keeps the focus on it, and saves the order", async () => {
    await open();
    const first = within(effects()).getByRole("button", { name: /poison/ });
    first.focus();
    await fireEvent.keyDown(first, { key: "ArrowDown", altKey: true });
    expect(sentences()).toEqual(["1 Apply haste", "2 Apply poison"]);
    await waitFor(() =>
      expect(document.activeElement?.textContent).toContain("Apply poison"),
    );
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(
      put.mock.calls[0][1].body.data.effects.map(
        (e: { effect: { status: string } }) => e.effect.status,
      ),
    ).toEqual(["haste", "poison"]);
    // Alt+Up undoes the move by hand; the first entry cannot go higher.
    const last = within(effects()).getByRole("button", { name: /poison/ });
    await fireEvent.keyDown(last, { key: "ArrowUp", altKey: true });
    await waitFor(() =>
      expect(sentences()).toEqual(["1 Apply poison", "2 Apply haste"]),
    );
    const top = within(effects()).getByRole("button", { name: /poison/ });
    await fireEvent.keyDown(top, { key: "ArrowUp", altKey: true });
    expect(sentences()).toEqual(["1 Apply poison", "2 Apply haste"]);
  });

  it("keeps the problems of an entry with it when it moves, and the selection", async () => {
    server.view = viewOf(doc, "h1", {
      problems: [
        {
          path: "content/skills/fireball.json",
          kind: "skills",
          id: "fireball",
          field: "effects[0].effect.turns",
          message: "Must be positive",
        },
      ],
    });
    const editor = await open();
    editor.select("effects[0]");
    expect(editor.problemsOfEntry("effects[0]")).toEqual(["Must be positive"]);
    editor.moveEntry("effects", 0, 1);
    expect(editor.problemsOfEntry("effects[0]")).toEqual([]);
    expect(editor.problemsOfEntry("effects[1]")).toEqual(["Must be positive"]);
    expect(editor.selected).toBe("effects[1]");
    expect(editor.problems[0].field).toBe("effects[1].effect.turns");
    // Undo brings back the old order and with it the old selection's place.
    editor.undo();
    expect(editor.entries("effects")).toEqual(doc.effects);
  });

  it("makes the edits of one group a single undo step, whatever time passes", async () => {
    const editor = await open();
    const named = (name: string) => ({ ...doc, name });
    editor.edit(named("a"), "gesture");
    await new Promise((resolve) => setTimeout(resolve, 1100));
    editor.edit(named("b"), "gesture");
    editor.edit(named("c"), "other");
    editor.edit(named("d"));
    editor.undo();
    expect(editor.data?.name).toBe("c");
    editor.undo();
    expect(editor.data?.name).toBe("b");
    editor.undo();
    expect(editor.data?.name).toBe("Fireball");
    expect(editor.canUndo).toBe(false);
  });

  it("selects an entry and shows its form and its JSON in Properties", async () => {
    await open();
    expect(screen.getByRole("heading", { name: "Definition" })).toBeTruthy();
    await fireEvent.click(
      within(effects()).getByRole("button", { name: /haste/ }),
    );
    expect(screen.getByRole("heading", { name: "Effect 2" })).toBeTruthy();
    expect(screen.getByLabelText("Turns")).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "JSON" }));
    const json = screen.getByLabelText("JSON") as HTMLTextAreaElement;
    expect(JSON.parse(json.value)).toEqual((doc.effects as unknown[])[1]);
    await fireEvent.input(json, {
      target: {
        value: JSON.stringify({
          effect: { type: "apply_status", status: "haste", turns: 9 },
        }),
      },
    });
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data.effects[1].effect.turns).toBe(9);
    // The header selects the definition again.
    await fireEvent.click(screen.getByRole("button", { name: "Fireball" }));
    expect(screen.getByRole("heading", { name: "Definition" })).toBeTruthy();
  });

  it("says in place that the JSON of a definition must be an object, and changes nothing", async () => {
    const editor = await open();
    await fireEvent.click(screen.getByRole("button", { name: "JSON" }));
    const json = screen.getByLabelText("JSON") as HTMLTextAreaElement;
    await fireEvent.input(json, { target: { value: "[]" } });
    expect(screen.getByRole("alert").textContent).toContain(
      "A definition must be a JSON object",
    );
    expect(editor.data).toEqual(doc);
    expect(editor.saveState).toBe("saved");
    await fireEvent.input(json, { target: { value: '{"id": "fireball"}' } });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(editor.data).toEqual({ id: "fireball" });
  });

  it("adds, duplicates and deletes entries, and shows a new one as incomplete", async () => {
    const editor = await open();
    await fireEvent.click(screen.getByRole("button", { name: "Add effect" }));
    expect(sentences()).toEqual([
      "1 Apply poison",
      "2 Apply haste",
      "3 Incomplete effect",
    ]);
    expect(editor.selected).toBe("effects[2]");
    expect(screen.getByRole("heading", { name: "Effect 3" })).toBeTruthy();
    expect(
      within(effects()).getByText(/Problem: this effect is incomplete/),
    ).toBeTruthy();
    await fireEvent.click(
      screen.getByRole("button", { name: "Duplicate effect 1" }),
    );
    expect(sentences()).toEqual([
      "1 Apply poison",
      "2 Apply poison",
      "3 Apply haste",
      "4 Incomplete effect",
    ]);
    expect(editor.selected).toBe("effects[1]");
    await fireEvent.click(
      screen.getByRole("button", { name: "Delete effect 2" }),
    );
    expect(editor.selected).toBe("");
    expect(sentences()).toEqual([
      "1 Apply poison",
      "2 Apply haste",
      "3 Incomplete effect",
    ]);
    await waitFor(saved);
    expect(put.mock.calls.at(-1)?.[1].body.data.effects).toHaveLength(3);
  });

  it("gives a duplicated entry that has an id a new id", async () => {
    const editor = await open();
    editor.editAt("effects[0]", { id: "a", effect: { type: "apply_status" } });
    editor.duplicateEntry("effects", 0);
    editor.duplicateEntry("effects", 0);
    expect(
      editor.entries("effects").map((entry) => (entry as { id?: string }).id),
    ).toEqual(["a", "a_3", "a_2", undefined]);
  });

  it("shows an entry the server calls incomplete with a problem marker", async () => {
    server.view = viewOf(
      {
        ...doc,
        effects: [{ effect: { type: "apply_status", status: "", turns: 1 } }],
      },
      "h1",
    );
    await open();
    expect(sentences()).toEqual(["1 Incomplete effect"]);
    expect(within(effects()).getByText(/Problem:/)).toBeTruthy();
  });

  it("focuses the field of a problem, and the nearest field above when it has none", async () => {
    const editor = await open();
    editor.reveal("effects[0].effect.turns");
    await waitFor(() =>
      expect(document.activeElement).toBe(screen.getByLabelText("Turns")),
    );
    expect(screen.getByRole("heading", { name: "Effect 1" })).toBeTruthy();
    expect(editor.focusRequest).toBeNull();

    editor.reveal("effects[1].effect.nothing.deeper");
    await waitFor(() =>
      expect(
        document.activeElement?.closest('[data-path="effect"]'),
      ).not.toBeNull(),
    );
    expect(screen.getByRole("heading", { name: "Effect 2" })).toBeTruthy();

    editor.reveal("name");
    await waitFor(() => expect(document.activeElement).toBe(nameInput()));
    expect(screen.getByRole("heading", { name: "Definition" })).toBeTruthy();

    // A field no form shows (the id) lands on the form itself.
    editor.reveal("id");
    await waitFor(() =>
      expect(document.activeElement?.getAttribute("data-selected")).toBe(""),
    );
  });

  it("shows the form again when a problem is revealed while the JSON is shown", async () => {
    const editor = await open();
    await fireEvent.click(screen.getByRole("button", { name: "JSON" }));
    editor.reveal("name");
    await waitFor(() => expect(document.activeElement).toBe(nameInput()));
  });
});

describe("conflicts", () => {
  it("shows a banner when a save finds the file changed, and Keep my version saves with force", async () => {
    server.stale = true;
    const editor = await open();
    await fireEvent.input(nameInput(), { target: { value: "Mine" } });
    const banner = await screen.findByRole("alert");
    expect(banner.textContent).toContain("changed on disk");
    expect(
      screen.getByText(/Not saved: the file changed on disk/),
    ).toBeTruthy();
    expect(put).toHaveBeenCalledOnce();
    // Nothing more is tried while the user has not chosen.
    await fireEvent.input(nameInput(), { target: { value: "Mine 2" } });
    await new Promise((r) => setTimeout(r, 80));
    expect(put).toHaveBeenCalledOnce();

    await fireEvent.click(
      screen.getByRole("button", { name: "Keep my version" }),
    );
    await waitFor(saved);
    expect(put).toHaveBeenCalledTimes(2);
    expect(put.mock.calls[1][1].body).toMatchObject({
      force: true,
      data: { name: "Mine 2" },
    });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(editor.saveState).toBe("saved");
  });

  it("Load the file replaces the edits with the file and keeps them in the history", async () => {
    server.stale = true;
    await open();
    await fireEvent.input(nameInput(), { target: { value: "Mine" } });
    await screen.findByRole("alert");
    server.view = viewOf({ ...doc, name: "On disk" }, "h9");
    await fireEvent.click(
      screen.getByRole("button", { name: "Load the file" }),
    );
    await waitFor(() => expect(nameInput().value).toBe("On disk"));
    expect(screen.queryByRole("alert")).toBeNull();
    saved();
    expect(put).toHaveBeenCalledOnce();
    // Nothing was sent, and the edits are one undo away.
    await fireEvent.keyDown(nameInput(), { key: "z", ctrlKey: true });
    await waitFor(() => expect(nameInput().value).toBe("Mine"));
  });

  it("says why Load the file failed, and tries again", async () => {
    server.stale = true;
    await open();
    await fireEvent.input(nameInput(), { target: { value: "Mine" } });
    await screen.findByRole("alert");
    get.mockResolvedValueOnce({
      error: { error: { message: "Cannot read the file" } },
      response: new Response(null, { status: 500 }),
    });
    await fireEvent.click(
      screen.getByRole("button", { name: "Load the file" }),
    );
    expect(await screen.findByText("Cannot read the file")).toBeTruthy();
    await fireEvent.click(
      screen.getByRole("button", { name: "Load the file" }),
    );
    await waitFor(() =>
      expect(screen.queryByText("Cannot read the file")).toBeNull(),
    );
  });

  it("reloads a file that changed on disk when nothing is pending, and says so", async () => {
    const editor = await open();
    server.view = viewOf({ ...doc, name: "Elsewhere" }, "h5");
    await editor.onRevision(2);
    await waitFor(() => expect(nameInput().value).toBe("Elsewhere"));
    expect(
      screen.getByText("The file changed on disk and was reloaded."),
    ).toBeTruthy();
    expect(put).not.toHaveBeenCalled();
    // The reload is a step of the history.
    await fireEvent.keyDown(nameInput(), { key: "z", ctrlKey: true });
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
  });

  it("starts a new history when a rename rewrote the file, but only once", async () => {
    const editor = await open();
    editor.expectRewrite();
    server.view = viewOf({ ...doc, name: "Rewritten" }, "h5");
    await editor.onRevision(2);
    await waitFor(() => expect(nameInput().value).toBe("Rewritten"));
    // Undoing the rewrite would write the old references back.
    expect(editor.canUndo).toBe(false);
    await fireEvent.keyDown(nameInput(), { key: "z", ctrlKey: true });
    expect(nameInput().value).toBe("Rewritten");
    // The next change on disk is an ordinary one.
    server.view = viewOf({ ...doc, name: "Elsewhere" }, "h6");
    await editor.onRevision(3);
    await waitFor(() => expect(nameInput().value).toBe("Elsewhere"));
    await fireEvent.keyDown(nameInput(), { key: "z", ctrlKey: true });
    await waitFor(() => expect(nameInput().value).toBe("Rewritten"));
  });

  it("does not spend the expected rewrite on a revision that left the file as it was", async () => {
    const editor = await open();
    editor.expectRewrite();
    // Someone else's change elsewhere: the file's hash is the same.
    await editor.onRevision(2);
    server.view = viewOf({ ...doc, name: "Rewritten" }, "h5");
    await editor.onRevision(3);
    await waitFor(() => expect(nameInput().value).toBe("Rewritten"));
    expect(editor.canUndo).toBe(false);
  });

  it("goes back to adding a step when the rewrite it expected is cancelled", async () => {
    const editor = await open();
    editor.expectRewrite();
    editor.cancelRewrite();
    server.view = viewOf({ ...doc, name: "Elsewhere" }, "h5");
    await editor.onRevision(2);
    await waitFor(() => expect(nameInput().value).toBe("Elsewhere"));
    expect(editor.canUndo).toBe(true);
  });

  it("does not overwrite pending edits with a change on disk: it asks", async () => {
    const editor = await open();
    await fireEvent.input(nameInput(), { target: { value: "Mine" } });
    server.view = viewOf({ ...doc, name: "Elsewhere" }, "h5");
    await editor.onRevision(2);
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(nameInput().value).toBe("Mine");
    await new Promise((r) => setTimeout(r, 80));
    expect(put).not.toHaveBeenCalled();
  });

  it("takes in what others changed without touching the document", async () => {
    const editor = await open();
    server.view = viewOf(doc, "h1", { summary: "Does other things." });
    await editor.onRevision(2);
    await waitFor(() =>
      expect(screen.getByText("Does other things.")).toBeTruthy(),
    );
    expect(screen.queryByText(/reloaded/)).toBeNull();
    // A revision it already knows is not looked at again.
    get.mockClear();
    await editor.onRevision(2);
    expect(get).not.toHaveBeenCalled();
  });

  it("does not take a file written by its own save in flight for a change on disk", async () => {
    const editor = await open();
    let release!: () => void;
    const gate = new Promise<void>((resolve) => (release = resolve));
    // The file is written, but the answer is held back.
    put.mockImplementationOnce(
      async (_url: string, init: { body: { data: Doc } }) => {
        server.saves += 1;
        server.revision += 1;
        server.view = viewOf(init.body.data, `h${server.saves + 1}`);
        await gate;
        return ok({ ...server.view, revision: server.revision });
      },
    );
    await fireEvent.input(nameInput(), { target: { value: "Mine" } });
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    const check = editor.onRevision(5);
    await new Promise((r) => setTimeout(r, 40));
    expect(screen.queryByRole("alert")).toBeNull();
    release();
    await check;
    await waitFor(saved);
    expect(screen.queryByRole("alert")).toBeNull();
    expect(editor.saveState).toBe("saved");
    expect(nameInput().value).toBe("Mine");
  });

  it("does not go back to an older file when a check started before its save ends after it", async () => {
    const editor = await open();
    let release!: () => void;
    const gate = new Promise<void>((resolve) => (release = resolve));
    // Served before the save lands, delivered after it has finished.
    const older = server.view;
    get.mockImplementationOnce(async () => {
      await gate;
      return ok(older);
    });
    const check = editor.onRevision(2);
    await fireEvent.input(nameInput(), { target: { value: "Mine" } });
    await waitFor(saved);
    release();
    await check;
    expect(nameInput().value).toBe("Mine");
    expect(screen.queryByText(/reloaded/)).toBeNull();
    // The next save starts from the hash of the one that was made.
    await fireEvent.input(nameInput(), { target: { value: "Mine 2" } });
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2));
    expect(put.mock.calls[1][1].body.base_hash).toBe("h2");
    await waitFor(saved);
  });

  it("does not look again at the revision of its own save", async () => {
    await open();
    await fireEvent.input(nameInput(), { target: { value: "Mine" } });
    await waitFor(saved);
    get.mockClear();
    await project.sync(server.revision);
    expect(get.mock.calls.map((call) => call[0])).not.toContain(
      "/api/content/{kind}/{content_id}",
    );
  });
});

describe("a file that cannot be edited", () => {
  it("says so and shows its text", async () => {
    server.view = viewOf(null, "h1", {
      text: "{ this is not json",
      summary: null,
      problems: [
        {
          path: "content/skills/fireball.json",
          kind: "skills",
          id: "fireball",
          field: "",
          message: "Not valid JSON",
        },
      ],
    });
    const editor = new EditorState({ kind: "skills", id: "fireball" });
    editors.push(editor);
    await waitFor(() => expect(editor.phase).toBe("unreadable"));
    render(Editor, { editor, onopen: vi.fn() });
    render(EditorProperties, { editor });
    expect(screen.getByRole("alert").textContent).toContain("Not valid JSON");
    expect(screen.getByRole("region", { name: "File text" }).textContent).toBe(
      "{ this is not json",
    );
  });

  it("shows why a definition could not be loaded, with Retry", async () => {
    get.mockResolvedValueOnce({
      error: { error: { message: 'No skill named "fireball"' } },
      response: new Response(null, { status: 404 }),
    });
    const editor = new EditorState({ kind: "skills", id: "fireball" });
    editors.push(editor);
    await waitFor(() => expect(editor.phase).toBe("failed"));
    render(Editor, { editor, onopen: vi.fn() });
    expect(screen.getByRole("alert").textContent).toContain(
      'No skill named "fireball"',
    );
    await fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(editor.phase).toBe("ready"));
  });
});

describe("leaving the page", () => {
  it("sends the pending edit with keepalive, so that it outlives the page", async () => {
    await open();
    await fireEvent.input(nameInput(), { target: { value: "Mine" } });
    window.dispatchEvent(new Event("pagehide"));
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].keepalive).toBe(true);
    expect(put.mock.calls[0][1].body.data.name).toBe("Mine");
  });

  it("does not use keepalive for a save in the page's lifetime", async () => {
    await open();
    await fireEvent.input(nameInput(), { target: { value: "Mine" } });
    await waitFor(saved);
    expect(put.mock.calls[0][1].keepalive).toBe(false);
  });
});

describe("saving that fails", () => {
  it("says why, and Try again saves", async () => {
    await open();
    put.mockResolvedValueOnce({
      error: { error: { message: "Disk is full" } },
      response: new Response(null, { status: 500 }),
    });
    await fireEvent.input(nameInput(), { target: { value: "Mine" } });
    expect(await screen.findByText("Not saved: Disk is full")).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(saved);
    expect(put).toHaveBeenCalledTimes(2);
  });
});
