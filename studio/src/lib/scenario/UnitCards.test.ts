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
import { EditorState } from "../editor/editor.svelte";
import { project } from "../state/project.svelte";
import { removeBoard } from "./edit";
import { library, serve, skirmish } from "./scenario.fixture";
import UnitCards from "./UnitCards.svelte";

const get = vi.hoisted(() => vi.fn());
const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: put },
}));

let editors: EditorState[] = [];

async function open() {
  serve(get, put, removeBoard(skirmish));
  const editor = new EditorState({ kind: "scenarios", id: "skirmish" });
  editors.push(editor);
  await waitFor(() => expect(editor.phase).toBe("ready"));
  render(UnitCards, { editor });
  await waitFor(() => expect(screen.getByText("Iron Knight")).toBeTruthy());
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

describe("UnitCards", () => {
  it("shows the player's units, then the opponent's, then the reserve apart", async () => {
    await open();
    const regions = screen.getAllByRole("region").map((r) => r.ariaLabel);
    expect(regions).toEqual(["Player", "Opponent", "Reserve"]);
    const names = (label: string) =>
      within(screen.getByRole("region", { name: label }))
        .getAllByRole("button")
        .map((button) => button.querySelector(".name")?.textContent);
    expect(names("Player")).toEqual(["Iron Knight", "Ash Archer"]);
    expect(names("Opponent")).toEqual(["Goblin", "Rogue"]);
    expect(names("Reserve")).toEqual(["Goblin"]);
  });

  it("selects the entry of the card that is pressed", async () => {
    const editor = await open();
    const card = screen.getByRole("button", { name: /Rogue/ });
    await fireEvent.click(card);
    expect(editor.selected).toBe("units[3]");
    expect(card.getAttribute("aria-pressed")).toBe("true");
  });
});
