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
import PresentationEditorView from "./PresentationEditor.svelte";
import { PresentationEditor } from "./presentationEditor.svelte";
import { presentation } from "./presentation.svelte";

const get = vi.hoisted(() => vi.fn());
const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: put },
}));

type Doc = Record<string, unknown>;

const summary = {
  name: "Test",
  path: "/test",
  revision: 1,
  seed: 7,
  team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
  counts: {},
  problems: 0,
};

const entry = (kind: string, id: string, name: string | null = null) => ({
  kind: kind as "units",
  id,
  path: `content/${kind}/${id}.json`,
  name,
  problems: 0,
  playable: null,
  unplayable_reason: null,
});

const library = [
  entry("units", "knight", "Knight"),
  entry("units", "goblin", "Goblin"),
  entry("statuses", "burn", "Burn"),
  entry("elements", "fire", "Fire"),
  entry("zones", "lava", "Lava"),
  entry("scenarios", "arena", "Arena"),
];

const server = {
  data: {} as Doc,
  hash: "h1",
  saves: 0,
  problems: [] as { field: string; message: string; path: string }[],
  /** A save that is not forced answers 409 while this is set. */
  stale: false,
  /** What the units of the arena are; null makes the request fail. */
  arena: [
    { id: "pippo", name: "Pippo", model: "knight" },
    { id: "bruto", name: "Bruto", model: null },
  ] as { id: string; name: string; model: string | null }[] | null,
};

const ok = (data: unknown) => ({ data, response: new Response(null) });
const refused = (status: number, message: string) => ({
  error: { error: { message } },
  response: new Response(null, { status }),
});

function view() {
  return {
    data: server.data,
    hash: server.hash,
    problems: server.problems,
    revision: 1,
  };
}

function install() {
  server.data = { format: 1, units: {}, scenario_units: {} };
  server.hash = "h1";
  server.saves = 0;
  server.problems = [];
  server.stale = false;
  server.arena = [
    { id: "pippo", name: "Pippo", model: "knight" },
    { id: "bruto", name: "Bruto", model: null },
  ];
  get.mockReset();
  put.mockReset();
  get.mockImplementation(async (url: string) => {
    if (url === "/api/presentation") return ok(view());
    if (url === "/api/assets") return ok([{ name: "knight.png", size: 10 }]);
    if (url === "/api/library") return ok(library);
    if (url === "/api/content/scenarios/{scenario_id}/units") {
      return server.arena === null
        ? refused(500, "The scenario cannot be read")
        : ok({
            units: server.arena.map((unit, index) => ({
              index,
              position: null,
              team: "player",
              facing: null,
              values: {},
              sources: {},
              problems: [],
              ...unit,
            })),
            reserve: [],
            revision: 1,
          });
    }
    return ok([]);
  });
  put.mockImplementation(async (url: string, init: { body: Doc }) => {
    if (url === "/api/project/settings") {
      project.summary = project.summary && { ...project.summary };
      return ok({
        ...summary,
        team_colours: init.body.team_colours,
        revision: 3,
      });
    }
    if (server.stale && !init.body.force) {
      return refused(409, "presentation.json changed on disk");
    }
    server.saves += 1;
    server.data = init.body.data as Doc;
    server.hash = `h${server.saves + 1}`;
    return ok({ ...view(), revision: 1 + server.saves });
  });
}

let editors: PresentationEditor[] = [];

async function open(data?: Doc) {
  if (data) server.data = { format: 1, ...data };
  const editor = new PresentationEditor({ delay: 20 });
  editors.push(editor);
  await waitFor(() => expect(editor.phase).toBe("ready"));
  render(PresentationEditorView, { editor });
  return editor;
}

const row = (name: string) => screen.getByRole("group", { name });
const saved = () => expect(screen.getByText("Saved")).toBeTruthy();
const select = (name: string, label: string) =>
  within(row(name)).getByLabelText(label) as HTMLSelectElement;

beforeEach(() => {
  cleanup();
  project.close();
  project.summary = { ...summary };
  project.library = library;
  project.libraryLoaded = true;
  presentation.forget();
  presentation.images = ["knight.png", "goblin.png"];
  install();
});

afterEach(async () => {
  cleanup();
  await Promise.all(editors.map((editor) => editor.dispose()));
  editors = [];
});

describe("the sections", () => {
  it("has a row for every unit model, status, element and zone, and for every unit of every scenario", async () => {
    await open();
    for (const name of ["Knight", "Goblin", "Burn", "Fire", "Lava"]) {
      expect(row(name)).toBeTruthy();
    }
    await waitFor(() => expect(row("Pippo")).toBeTruthy());
    const arena = screen.getByRole("group", { name: "Arena" });
    expect(within(arena).getAllByRole("group").length).toBe(2);
    expect(
      screen
        .getAllByRole("heading", { level: 3 })
        .map((heading) => heading.textContent),
    ).toEqual([
      "Teams",
      "Unit models",
      "Scenario units",
      "Statuses",
      "Elements",
      "Zones",
    ]);
  });

  it("says when the units of a scenario cannot be read, and goes on with the others", async () => {
    server.arena = null;
    await open();
    await screen.findByText("Its units could not be read.");
    expect(row("Knight")).toBeTruthy();
  });

  it("lists the problems of the file, which leave the entries out", async () => {
    server.problems = [
      {
        path: "presentation.json",
        field: "statuses.burn.colour",
        message: "String should match pattern",
      },
    ];
    await open();
    const notice = screen.getByRole("alert");
    expect(notice.textContent).toContain("statuses.burn.colour");
    expect(notice.textContent?.replace(/\s+/g, " ")).toContain(
      "next save leaves out what could not be read",
    );
  });
});

describe("editing a look", () => {
  it("saves once after the delay, and Ctrl+Z puts the look back", async () => {
    await open();
    await fireEvent.change(select("Knight", "Shape"), {
      target: { value: "hexagon" },
    });
    expect(screen.getByText("Saving…")).toBeTruthy();
    await waitFor(saved);
    expect(put).toHaveBeenCalledOnce();
    expect(put.mock.calls[0][1].body).toEqual({
      project: "/test",
      base_hash: "h1",
      data: {
        format: 1,
        units: { knight: { shape: "hexagon" } },
        scenario_units: {},
      },
      force: false,
    });
    await fireEvent.keyDown(select("Knight", "Shape"), {
      key: "z",
      ctrlKey: true,
    });
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2));
    expect(put.mock.calls[1][1].body.data.units).toEqual({});
    await waitFor(saved);
  });

  it("shows the change in the row's preview at once, before it is saved", async () => {
    await open();
    const colour = within(row("Burn")).getByLabelText("Colour, as hex");
    await fireEvent.input(colour, { target: { value: "#123456" } });
    await fireEvent.change(colour);
    const badge = within(row("Burn")).getByRole("img").firstElementChild;
    expect(badge?.getAttribute("style")).toContain("rgb(18, 52, 86)");
    expect(put).not.toHaveBeenCalled();
  });

  it("'Use the default' takes the field out, and the look when it is the last", async () => {
    await open({
      units: { knight: { shape: "square", colour: "#112233" } },
    });
    await fireEvent.click(
      within(row("Knight")).getByRole("button", {
        name: "Use the default shape",
      }),
    );
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data.units).toEqual({
      knight: { colour: "#112233" },
    });
    await fireEvent.click(
      within(row("Knight")).getByRole("button", {
        name: "Use the default colour",
      }),
    );
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2));
    expect(put.mock.calls[1][1].body.data.units).toEqual({});
    expect(
      within(row("Knight")).queryByRole("button", { name: /Use the default/ }),
    ).toBeNull();
  });

  it("writes a unit of a scenario under the scenario, and drops them both when it is cleared", async () => {
    await open();
    const pippo = await waitFor(() => row("Pippo"));
    await fireEvent.input(within(pippo).getByLabelText("Initials"), {
      target: { value: "PP" },
    });
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data.scenario_units).toEqual({
      arena: { pippo: { initials: "PP" } },
    });
    await fireEvent.click(
      within(row("Pippo")).getByRole("button", {
        name: "Use the default initials",
      }),
    );
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2));
    expect(put.mock.calls[1][1].body.data.scenario_units).toEqual({});
  });

  it("warns when a colour is under 3:1 on a board, and shows the ratios", async () => {
    await open({ statuses: { burn: { colour: "#e8dfca" } } });
    const burn = within(row("Burn"));
    expect(burn.getByRole("status").textContent).toContain(
      "Under 3:1 on the light board",
    );
    expect(burn.getByText(/On the board: 1\.0:1 light/)).toBeTruthy();
    // A colour that shows on both boards has no warning.
    await fireEvent.input(burn.getByLabelText("Colour, as hex"), {
      target: { value: "#b8321c" },
    });
    await fireEvent.change(burn.getByLabelText("Colour, as hex"));
    expect(within(row("Burn")).queryByRole("status")).toBeNull();
  });

  it("refuses a colour that is not six hex digits, and saves nothing", async () => {
    await open();
    const hex = within(row("Burn")).getByLabelText("Colour, as hex");
    await fireEvent.input(hex, { target: { value: "#12" } });
    await fireEvent.change(hex);
    expect(
      within(row("Burn")).getByText("Use six hex digits, such as #2f7fd0."),
    ).toBeTruthy();
    await new Promise((r) => setTimeout(r, 60));
    expect(put).not.toHaveBeenCalled();
  });

  it("takes an icon by its name from the search, and sets it", async () => {
    await open();
    const burn = within(row("Burn"));
    await fireEvent.click(burn.getByRole("button", { name: "Choose icon" }));
    await fireEvent.input(burn.getByLabelText("Search icons"), {
      target: { value: "flam" },
    });
    expect(burn.queryByRole("button", { name: "archer" })).toBeNull();
    await fireEvent.click(burn.getByRole("button", { name: "flame" }));
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data.statuses).toEqual({
      burn: { icon: "flame" },
    });
    // The picker closed with the choice.
    expect(burn.queryByLabelText("Search icons")).toBeNull();
  });

  it("says when an icon or an image is not in the set, and offers the way out", async () => {
    await open({
      statuses: { burn: { icon: "unicorn" } },
      units: { knight: { sprite: "gone.png" } },
    });
    expect(within(row("Burn")).getByText("Unknown icon: unicorn")).toBeTruthy();
    expect(
      within(row("Knight")).getByText("Unknown image: gone.png"),
    ).toBeTruthy();
    await fireEvent.click(
      within(row("Burn")).getByRole("button", { name: "Use the default icon" }),
    );
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data.statuses).toEqual({});
    // An image of the project replaces the missing one.
    const knight = within(row("Knight"));
    await fireEvent.click(knight.getByRole("button", { name: "Choose image" }));
    await fireEvent.click(knight.getByRole("button", { name: "goblin.png" }));
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2));
    expect(put.mock.calls[1][1].body.data.units.knight).toEqual({
      sprite: "goblin.png",
    });
  });
});

describe("what is not used", () => {
  it("lists the looks of contents the project lacks, and Remove deletes one", async () => {
    await open({
      units: { ghost: { shape: "square" } },
      zones: { lava: { pattern: "dots" } },
      scenario_units: { arena: { pippo: { initials: "PP" }, nobody: {} } },
    });
    await waitFor(() => expect(row("Pippo")).toBeTruthy());
    const section = screen.getByRole("region", { name: "Not used" });
    expect(
      within(section)
        .getAllByRole("group")
        .map((group) => group.getAttribute("aria-label")),
    ).toEqual(["ghost, not used", "nobody, not used"]);
    await fireEvent.click(
      within(section).getByRole("button", { name: "Remove the look of ghost" }),
    );
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data.units).toEqual({});
    expect(screen.queryByRole("group", { name: "ghost, not used" })).toBeNull();
  });

  it("has no such section when every look is used", async () => {
    await open({ units: { knight: { shape: "square" } } });
    expect(screen.queryByRole("region", { name: "Not used" })).toBeNull();
  });
});

describe("the teams", () => {
  it("saves a team colour with the project settings, with the name and the seed the project has", async () => {
    await open();
    const teams = within(screen.getByRole("region", { name: "Teams" }));
    const hex = teams.getByLabelText("Player colour, as hex");
    await fireEvent.input(hex, { target: { value: "#112233" } });
    await fireEvent.change(hex);
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][0]).toBe("/api/project/settings");
    expect(put.mock.calls[0][1].body).toEqual({
      project: "/test",
      name: "Test",
      seed: 7,
      team_colours: { player: "#112233", opponent: "#d4552f" },
    });
    await waitFor(() =>
      expect(project.summary?.team_colours.player).toBe("#112233"),
    );
  });

  it("says why a team colour was not saved", async () => {
    await open();
    put.mockResolvedValueOnce(refused(409, "Another project is open: other"));
    const hex = screen.getByLabelText("Opponent colour, as hex");
    await fireEvent.input(hex, { target: { value: "#112233" } });
    await fireEvent.change(hex);
    await screen.findByText("Another project is open: other");
  });
});

describe("Edit look", () => {
  it("brings the row of the look forward and focuses its first control", async () => {
    const editor = await open();
    editor.reveal({ section: "units", id: "goblin" });
    await waitFor(() =>
      expect(document.activeElement).toBe(select("Goblin", "Shape")),
    );
    expect(editor.focusRequest).toBeNull();
  });

  it("waits for the units of a scenario to arrive", async () => {
    const editor = await open();
    editor.reveal({
      section: "scenario_units",
      scenario: "arena",
      id: "bruto",
    });
    await waitFor(() =>
      expect(document.activeElement).toBe(select("Bruto", "Shape")),
    );
  });
});

describe("the file", () => {
  it("shows the conflict of a save, like a definition does, and Keep my version saves with force", async () => {
    server.stale = true;
    await open();
    await fireEvent.change(select("Knight", "Shape"), {
      target: { value: "square" },
    });
    const banner = await screen.findByRole("alert");
    expect(banner.textContent).toContain("presentation.json changed on disk");
    await fireEvent.click(
      screen.getByRole("button", { name: "Keep my version" }),
    );
    await waitFor(saved);
    expect(put.mock.calls[1][1].body).toMatchObject({ force: true });
  });

  it("takes in a rewrite by a rename as a new file, with no conflict and nothing to undo", async () => {
    const editor = await open({ units: { goblin: { shape: "square" } } });
    editor.expectRewrite();
    server.data = { format: 1, units: { orc: { shape: "square" } } };
    server.hash = "h9";
    await editor.onRevision(2);
    await waitFor(() => expect(row("Goblin")).toBeTruthy());
    expect(screen.queryByRole("alert")).toBeNull();
    expect(editor.canUndo).toBe(false);
    expect(editor.data?.units).toEqual({ orc: { shape: "square" } });
  });

  it("says why it could not be loaded, with Retry", async () => {
    get.mockImplementation(async () => refused(500, "The disk is gone"));
    const editor = new PresentationEditor({ delay: 20 });
    editors.push(editor);
    await waitFor(() => expect(editor.phase).toBe("failed"));
    render(PresentationEditorView, { editor });
    expect(screen.getByText("The disk is gone")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Retry" })).toBeTruthy();
  });
});

const BAD = {
  path: "presentation.json",
  field: "statuses.burn.colour",
  message: "String should match pattern",
};
const NOT_JSON = {
  path: "presentation.json",
  field: "",
  message: "is not valid JSON",
};

describe.each([
  ["has an entry that does not validate", BAD],
  ["is not JSON", NOT_JSON],
])("a file that %s", (_name, problem) => {
  const settled = () => new Promise((r) => setTimeout(r, 60));

  it("is not edited, and nothing is written, until the designer says so", async () => {
    server.problems = [problem];
    const editor = await open();
    const notice = screen.getByRole("alert");
    expect(notice.textContent).toContain(problem.message);
    expect(notice.textContent?.replace(/\s+/g, " ")).toContain(
      "leaves out what could not be read",
    );
    expect(
      within(row("Knight")).getByLabelText("Shape").matches(":disabled"),
    ).toBe(true);
    // Nothing gets round the lock: the editor refuses edits itself.
    editor.setField({ section: "units", id: "knight" }, "shape", "square");
    editor.remove({ section: "units", id: "knight" });
    editor.undo();
    await editor.flush();
    await settled();
    expect(put).not.toHaveBeenCalled();
    expect(editor.data?.units).toEqual({});
    expect(editor.saved).toBe(true);
  });

  it("is edited and saved after Edit anyway, and the file's problems do not lock it again", async () => {
    server.problems = [problem];
    await open();
    await fireEvent.click(screen.getByRole("button", { name: "Edit anyway" }));
    await fireEvent.change(select("Knight", "Shape"), {
      target: { value: "square" },
    });
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data.units).toEqual({
      knight: { shape: "square" },
    });
    await waitFor(saved);
    // The answer to the save still lists a problem; the tab goes on.
    await fireEvent.change(select("Knight", "Shape"), {
      target: { value: "diamond" },
    });
    await waitFor(() => expect(put).toHaveBeenCalledTimes(2));
    expect(screen.queryByRole("button", { name: "Edit anyway" })).toBeNull();
  });

  it("becomes editable by itself once the file is repaired on disk", async () => {
    server.problems = [problem];
    const editor = await open();
    server.problems = [];
    server.data = {
      format: 1,
      units: {},
      statuses: { burn: { label: "BRN" } },
    };
    server.hash = "h5";
    await editor.onRevision(2);
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "Edit anyway" })).toBeNull(),
    );
    expect(
      within(row("Knight")).getByLabelText("Shape").matches(":disabled"),
    ).toBe(false);
  });
});

describe("a file that gets problems while the tab has edits in conflict", () => {
  it("Load the file reads it with the same rule", async () => {
    server.stale = true;
    await open();
    await fireEvent.change(select("Knight", "Shape"), {
      target: { value: "square" },
    });
    await screen.findByRole("button", { name: "Load the file" });
    server.problems = [BAD];
    server.hash = "h9";
    await fireEvent.click(
      screen.getByRole("button", { name: "Load the file" }),
    );
    await screen.findByRole("button", { name: "Edit anyway" });
    expect(put).toHaveBeenCalledOnce();
  });
});

describe("the keyboard", () => {
  it("goes to the button that opened the picker after an icon is picked, and after Escape", async () => {
    await open();
    const burn = within(row("Burn"));
    await fireEvent.click(burn.getByRole("button", { name: "Choose icon" }));
    await fireEvent.click(burn.getByRole("button", { name: "flame" }));
    await waitFor(() =>
      expect(document.activeElement).toBe(
        burn.getByRole("button", { name: "Choose icon" }),
      ),
    );
    await fireEvent.click(burn.getByRole("button", { name: "Choose icon" }));
    await fireEvent.keyDown(burn.getByLabelText("Search icons"), {
      key: "Escape",
    });
    expect(burn.queryByLabelText("Search icons")).toBeNull();
    await waitFor(() =>
      expect(document.activeElement).toBe(
        burn.getByRole("button", { name: "Choose icon" }),
      ),
    );
  });

  it("goes to the button that opened the picker after an image is picked", async () => {
    await open();
    const knight = within(row("Knight"));
    await fireEvent.click(knight.getByRole("button", { name: "Choose image" }));
    await fireEvent.click(knight.getByRole("button", { name: "goblin.png" }));
    await waitFor(() =>
      expect(document.activeElement).toBe(
        knight.getByRole("button", { name: "Choose image" }),
      ),
    );
  });

  it("goes to the field's first control after Use the default", async () => {
    await open({
      units: { knight: { shape: "square", colour: "#112233" } },
      statuses: { burn: { icon: "flame" } },
    });
    await fireEvent.click(
      within(row("Knight")).getByRole("button", {
        name: "Use the default shape",
      }),
    );
    await waitFor(() =>
      expect(document.activeElement).toBe(select("Knight", "Shape")),
    );
    await fireEvent.click(
      within(row("Knight")).getByRole("button", {
        name: "Use the default colour",
      }),
    );
    await waitFor(() =>
      expect((document.activeElement as HTMLInputElement).type).toBe("color"),
    );
    await fireEvent.click(
      within(row("Burn")).getByRole("button", { name: "Use the default icon" }),
    );
    await waitFor(() =>
      expect(document.activeElement).toBe(
        within(row("Burn")).getByRole("button", { name: "Choose icon" }),
      ),
    );
  });

  it("goes to the next row's Remove after Remove, to the heading after the last, to the tab's heading after the only one", async () => {
    await open({
      units: { ghost1: {}, ghost2: {}, ghost3: {} },
    });
    const remove = (id: string) =>
      screen.getByRole("button", { name: `Remove the look of ${id}` });
    await fireEvent.click(remove("ghost3"));
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("heading", { name: "Not used" }),
      ),
    );
    await fireEvent.click(remove("ghost1"));
    await waitFor(() => expect(document.activeElement).toBe(remove("ghost2")));
    await fireEvent.click(remove("ghost2"));
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("heading", { name: "Presentation" }),
      ),
    );
  });
});

describe("undo", () => {
  it("brings back a field sent to the default, and a look that was removed", async () => {
    const editor = await open({
      units: { knight: { shape: "square" }, ghost: { shape: "hexagon" } },
    });
    await fireEvent.click(
      within(row("Knight")).getByRole("button", {
        name: "Use the default shape",
      }),
    );
    await waitFor(() =>
      expect(editor.data?.units).toEqual({ ghost: { shape: "hexagon" } }),
    );
    await fireEvent.keyDown(row("Knight"), { key: "z", ctrlKey: true });
    await waitFor(() =>
      expect(editor.data?.units).toEqual({
        knight: { shape: "square" },
        ghost: { shape: "hexagon" },
      }),
    );
    await fireEvent.click(
      screen.getByRole("button", { name: "Remove the look of ghost" }),
    );
    await waitFor(() =>
      expect(editor.data?.units).toEqual({ knight: { shape: "square" } }),
    );
    await fireEvent.keyDown(row("Knight"), { key: "z", ctrlKey: true });
    await waitFor(() =>
      expect(editor.data?.units).toEqual({
        knight: { shape: "square" },
        ghost: { shape: "hexagon" },
      }),
    );
    await waitFor(saved);
    expect(put.mock.calls.at(-1)?.[1].body.data.units).toEqual({
      knight: { shape: "square" },
      ghost: { shape: "hexagon" },
    });
  });
});

describe("a colour typed in capitals", () => {
  it("is saved in lower case, with or without the #", async () => {
    await open();
    const hex = within(row("Burn")).getByLabelText("Colour, as hex");
    await fireEvent.input(hex, { target: { value: "ABCDEF" } });
    await fireEvent.change(hex);
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data.statuses).toEqual({
      burn: { colour: "#abcdef" },
    });
    expect((hex as HTMLInputElement).value).toBe("#abcdef");
  });
});

describe("the team colours", () => {
  const settingsCalls = () =>
    put.mock.calls.filter(([url]) => url === "/api/project/settings");

  it("build a second change on the first when it is made before the first is saved, and save them one after the other", async () => {
    await open();
    let release: () => void = () => {};
    put.mockImplementationOnce(
      (_url: string, init: { body: { team_colours: unknown } }) =>
        new Promise((resolve) => {
          release = () =>
            resolve(
              ok({
                ...summary,
                team_colours: init.body.team_colours,
                revision: 3,
              }),
            );
        }),
    );
    const player = screen.getByLabelText("Player colour, as hex");
    const opponent = screen.getByLabelText("Opponent colour, as hex");
    await fireEvent.input(player, { target: { value: "#112233" } });
    await fireEvent.change(player);
    await fireEvent.input(opponent, { target: { value: "#445566" } });
    await fireEvent.change(opponent);
    expect(settingsCalls()).toHaveLength(1);
    expect((player as HTMLInputElement).value).toBe("#112233");
    release();
    await waitFor(() => expect(settingsCalls()).toHaveLength(2));
    expect(settingsCalls()[1][1].body.team_colours).toEqual({
      player: "#112233",
      opponent: "#445566",
    });
  });

  it("go back to the project's colour in the field when the save fails", async () => {
    await open();
    put.mockResolvedValueOnce(refused(409, "Another project is open: other"));
    const hex = screen.getByLabelText(
      "Player colour, as hex",
    ) as HTMLInputElement;
    await fireEvent.input(hex, { target: { value: "#112233" } });
    await fireEvent.change(hex);
    await screen.findByText("Another project is open: other");
    await waitFor(() => expect(hex.value).toBe("#2f7fd0"));
  });
});

describe("Edit look for a row that is not coming", () => {
  it("waits for the file to load, and then focuses the row", async () => {
    const editor = new PresentationEditor({ delay: 20 });
    editors.push(editor);
    editor.reveal({ section: "units", id: "goblin" });
    render(PresentationEditorView, { editor });
    await waitFor(() =>
      expect(document.activeElement).toBe(select("Goblin", "Shape")),
    );
  });

  it("is dropped when the row is certainly not there, so it cannot take the focus later", async () => {
    const editor = await open();
    editor.reveal({ section: "units", id: "nothing" });
    await waitFor(() => expect(editor.focusRequest).toBeNull());
    editor.reveal({
      section: "scenario_units",
      scenario: "arena",
      id: "nobody",
    });
    await waitFor(() => expect(editor.focusRequest).toBeNull());
    expect(document.activeElement).toBe(document.body);
  });

  it("is dropped when the file could not be loaded", async () => {
    get.mockImplementation(async () => refused(500, "The disk is gone"));
    const editor = new PresentationEditor({ delay: 20 });
    editors.push(editor);
    editor.reveal({ section: "units", id: "goblin" });
    render(PresentationEditorView, { editor });
    await waitFor(() => expect(editor.focusRequest).toBeNull());
  });
});
