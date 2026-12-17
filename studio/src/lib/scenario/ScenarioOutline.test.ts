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
import { EditorState, type Doc } from "../editor/editor.svelte";
import { project, type LibraryEntry } from "../state/project.svelte";
import { tabKey } from "../state/tabs.svelte";
import { serve, viewOf } from "./scenario.fixture";
import ScenarioOutline from "./ScenarioOutline.svelte";
import UnitCards from "./UnitCards.svelte";

const get = vi.hoisted(() => vi.fn());
const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: put },
}));

const incendiario: Doc = {
  format: 2,
  id: "incendiario",
  name: "Incendiario and the marked boss",
  units: [
    { id: "incendiario", name: "Incendiario", team: "player" },
    { id: "boss", name: "Boss", team: "opponent" },
  ],
  reserve: [{ id: "scout", unit: "goblin", team: "opponent" }],
  objectives: [
    { id: "win", result: "victory", text: "Defeat the boss", condition: {} },
    { id: "fall", result: "defeat", text: "Incendiario must not fall" },
  ],
  direction: [{ trigger: { event: "battle_started" } }, { trigger: {} }],
};
const sentences = {
  "direction[0]": "When the battle starts, mark the boss.",
  "direction[1]": null,
};

const entry = (kind: LibraryEntry["kind"], id: string, problems = 0) => ({
  kind,
  id,
  name: null,
  path: `content/${kind}/${id}.json`,
  problems,
  playable: null,
  unplayable_reason: null,
});
const library = [
  entry("skills", "attack"),
  entry("skills", "fireball", 2),
  entry("units", "goblin", 1),
];
const entries = new Map(library.map((item) => [tabKey(item), item]));

let editors: EditorState[] = [];

const uses = [
  { kind: "skills", id: "attack" },
  { kind: "skills", id: "fireball" },
];

async function open(data: Doc = incendiario, used = uses) {
  serve(get, put, data, { sentences, uses: used });
  const editor = new EditorState({ kind: "scenarios", id: String(data.id) });
  editors.push(editor);
  await waitFor(() => expect(editor.phase).toBe("ready"));
  const onopen = vi.fn();
  render(ScenarioOutline, { editor, entries, onopen });
  // The names are the server's: the reserve's scout is a goblin.
  if (data === incendiario) await screen.findByText("Goblin");
  return { editor, onopen };
}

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
  project.library = library;
});

afterEach(async () => {
  cleanup();
  await Promise.all(editors.map((editor) => editor.dispose()));
  editors = [];
});

const section = (name: string) => screen.getByRole("region", { name });
const lines = (name: string) =>
  within(section(name))
    .getAllByRole("button")
    .map((button) => button.textContent?.replace(/\s+/g, " ").trim());

describe("ScenarioOutline", () => {
  it("lists the units, the reserve, the objectives and the direction", async () => {
    await open();
    expect(lines("Units")).toEqual(["Incendiario player", "Boss opponent"]);
    expect(lines("Reserve")).toEqual(["Goblin opponent"]);
    expect(lines("Objectives")).toEqual([
      "Defeat the boss victory",
      "Incendiario must not fall defeat",
    ]);
    expect(lines("Direction")).toEqual([
      "When the battle starts, mark the boss.",
      "Incomplete reaction",
    ]);
  });

  it("selects what a line names", async () => {
    const { editor } = await open();
    await fireEvent.click(screen.getByRole("button", { name: /^Boss/ }));
    expect(editor.selected).toBe("units[1]");
    await fireEvent.click(screen.getByRole("button", { name: /^Goblin/ }));
    expect(editor.selected).toBe("reserve[0]");
    await fireEvent.click(screen.getByRole("button", { name: /Defeat/ }));
    expect(editor.selected).toBe("objectives[0]");
    await fireEvent.click(
      screen.getByRole("button", { name: /mark the boss/ }),
    );
    expect(editor.selected).toBe("direction[0]");
  });

  it("opens the content it uses, marking what has problems", async () => {
    const { onopen } = await open();
    const used = section("Content it uses");
    await waitFor(() =>
      expect(within(used).getAllByRole("button")).toHaveLength(2),
    );
    expect(within(used).getByText("2 problems")).toBeTruthy();
    expect(within(used).queryByText(/1 problem\b/)).toBeNull();
    await fireEvent.click(
      within(used).getByRole("button", { name: /fireball/ }),
    );
    expect(onopen).toHaveBeenCalledWith({ kind: "skills", id: "fireball" });
  });

  it("says in a few words that a section has nothing in it", async () => {
    await open({ format: 2, id: "empty", units: [] }, []);
    expect(section("Units").textContent).toContain("No units.");
    expect(section("Reserve").textContent).toContain("No reserve.");
    expect(section("Objectives").textContent).toContain("No objectives.");
    expect(section("Direction").textContent).toContain("No reactions.");
    expect(section("Content it uses").textContent).toContain(
      "It uses nothing.",
    );
  });

  it("shares one fetch of the units with the cards", async () => {
    const { editor } = await open();
    render(UnitCards, { editor });
    await waitFor(() => expect(screen.getAllByText("Boss").length).toBe(2));
    const fetches = get.mock.calls.filter(([url]) => url.endsWith("/units"));
    expect(fetches).toHaveLength(1);
  });

  it("asks for the units again when the project's revision changes", async () => {
    await open();
    const asked = () =>
      get.mock.calls.filter(([url]) => url.endsWith("/units")).length;
    expect(asked()).toBe(1);
    project.summary = { ...project.summary!, revision: 2 };
    await waitFor(() => expect(asked()).toBe(2));
  });

  describe("while the scenario is not ready", () => {
    /** Opens an outline whose scenario answers `answer`, instead of the file. */
    function openWhen(answer: () => unknown) {
      serve(get, put, incendiario);
      const served = get.getMockImplementation()!;
      get.mockImplementation(async (url: string, init?: unknown) =>
        url.endsWith("/units") || url.startsWith("/api/library")
          ? served(url, init)
          : answer(),
      );
      const editor = new EditorState({ kind: "scenarios", id: "incendiario" });
      editors.push(editor);
      render(ScenarioOutline, { editor, entries, onopen: vi.fn() });
      return editor;
    }
    const asked = () =>
      get.mock.calls.filter(([url]) => url.endsWith("/units")).length;
    const none = () => screen.queryByRole("region");

    it("says it is loading, and does not ask for the units yet", async () => {
      openWhen(() => new Promise(() => undefined));
      expect(screen.getByText("Loading the scenario…")).toBeTruthy();
      expect(none()).toBeNull();
      expect(screen.queryByText(/No units/)).toBeNull();
      expect(asked()).toBe(0);
    });

    it("says the scenario could not be loaded", async () => {
      const editor = openWhen(() => ({
        error: { error: { message: "The disk is gone" } },
        response: new Response(null, { status: 500 }),
      }));
      await waitFor(() => expect(editor.phase).toBe("failed"));
      expect(
        screen.getByText("The scenario could not be loaded."),
      ).toBeTruthy();
      expect(none()).toBeNull();
      expect(asked()).toBe(0);
    });

    it("says the file is not readable", async () => {
      const editor = openWhen(() => ({
        data: { ...viewOf({}, "h"), data: "[1, 2", text: "[1, 2" },
        response: new Response(null),
      }));
      await waitFor(() => expect(editor.phase).toBe("unreadable"));
      expect(screen.getByText(/not a JSON object/)).toBeTruthy();
      expect(none()).toBeNull();
      expect(asked()).toBe(0);
    });
  });

  it("asks for the units even when the project has no revision to tell", async () => {
    project.summary = null;
    await open();
    expect(
      get.mock.calls.filter(([url]) => url.endsWith("/units")),
    ).toHaveLength(1);
  });
});
