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
import { project } from "../state/project.svelte";
import {
  fighter,
  library,
  quarters,
  quartersViews,
  serve,
} from "./scenario.fixture";
import UnitSources from "./UnitSources.svelte";

const get = vi.hoisted(() => vi.fn());
const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: put },
}));

let editors: EditorState[] = [];

async function open(
  selected: string,
  props: { oneditlook?: (unit: { id: string }) => void } = {},
  scenario: Doc = quarters,
  units: (data: Doc) => unknown = quartersViews,
) {
  serve(get, put, scenario, { units, models: { fighter } });
  const editor = new EditorState({ kind: "scenarios", id: "two_vs_two" });
  editors.push(editor);
  await waitFor(() => expect(editor.phase).toBe("ready"));
  editor.select(selected);
  render(UnitSources, { editor, ...props });
  return editor;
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

const row = (label: string) => {
  const found = screen
    .getAllByRole("row")
    .find((r) => r.querySelector("th")?.textContent === label);
  if (!found) throw new Error(`No row ${label}`);
  return found;
};
const useModels = (label: string) =>
  within(row(label)).queryByRole("button", { name: /Use the model's/ });

describe("UnitSources", () => {
  it("says where each value of a unit comes from", async () => {
    await open("units[0]");
    await waitFor(() => expect(row("Skills")).toBeTruthy());
    expect(row("Skills").textContent).toContain("attack, poison_dart");
    expect(row("Skills").textContent).toContain("set here");
    expect(row("Attack").textContent).toContain("20");
    expect(row("Attack").textContent).toContain("from the model");
    expect(row("Boss").textContent).toContain("default");
    expect(row("ap: max").textContent).toContain("every unit has it");
  });

  it("offers the model's value where the unit replaces one the model gives", async () => {
    await open("units[0]");
    await waitFor(() => expect(useModels("Skills")).toBeTruthy());
    // The unit's own name replaces the model's, and the passives are nobody's.
    expect(useModels("Name")).toBeTruthy();
    expect(useModels("Attack")).toBeNull();
    expect(useModels("Passives")).toBeNull();
    expect(useModels("Boss")).toBeNull();
  });

  it("goes back to the model's value in one step that undo takes back", async () => {
    const editor = await open("units[0]");
    await waitFor(() => expect(useModels("Skills")).toBeTruthy());
    await fireEvent.click(useModels("Skills")!);
    const unit = () => (editor.data?.units as Record<string, unknown>[])[0];
    expect("skills" in unit()).toBe(false);
    expect(unit().name).toBe("Pippo");
    editor.undo();
    expect(unit().skills).toEqual(["attack", "poison_dart"]);
    expect(editor.canUndo).toBe(false);
  });

  it("leaves no empty parent behind when the last override of a group goes", async () => {
    const editor = await open("units[1]");
    await waitFor(() => expect(useModels("Attack")).toBeTruthy());
    await fireEvent.click(useModels("Attack")!);
    expect(editor.data?.units).toContainEqual({
      id: "pluto",
      unit: "fighter",
      team: "player",
    });
  });

  it("tells the problems of a unit whose model is missing, and shows no values", async () => {
    await open("units[2]");
    await waitFor(() =>
      expect(screen.getByRole("alert").textContent).toContain(
        'unknown unit model "lost_model"',
      ),
    );
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("matches a unit that has no id with what the server says of it", async () => {
    const entry = { team: "player", unit: "lost_model" };
    await open("units[0]", {}, { ...quarters, units: [entry] }, () => ({
      units: [
        {
          index: 0,
          id: "",
          name: "",
          team: "player",
          model: "lost_model",
          position: null,
          facing: null,
          values: {},
          sources: {},
          problems: ["id: Field required"],
        },
      ],
      reserve: [],
      revision: 1,
    }));
    await waitFor(() =>
      expect(screen.getByRole("alert").textContent).toContain(
        "id: Field required",
      ),
    );
  });

  it("waits for the server when the unit is not in its answer yet", async () => {
    const editor = await open("units[0]");
    editor.addEntry("units");
    await waitFor(() =>
      expect(
        screen.getByText(/once the server has read the unit/i),
      ).toBeTruthy(),
    );
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("shows the token, with an Edit look link only when something takes it", async () => {
    await open("units[0]");
    await waitFor(() => expect(row("Skills")).toBeTruthy());
    expect(screen.getByRole("img", { name: "Pippo, player" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Edit look" })).toBeNull();
    cleanup();
    const oneditlook = vi.fn();
    await open("units[0]", { oneditlook });
    await fireEvent.click(
      await screen.findByRole("button", { name: "Edit look" }),
    );
    expect(oneditlook).toHaveBeenCalledWith(
      expect.objectContaining({ id: "pippo", model: "fighter" }),
    );
  });
});
