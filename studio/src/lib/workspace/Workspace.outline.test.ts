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
import type { Doc } from "../editor/editor.svelte";
import { presentation } from "../presentation/presentation.svelte";
import {
  fighter,
  quarters,
  quartersViews,
  serve,
  skirmish,
} from "../scenario/scenario.fixture";
import { project } from "../state/project.svelte";
import { selection } from "../state/selection.svelte";
import Workspace from "./Workspace.svelte";

const get = vi.hoisted(() => vi.fn());
const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: put },
}));

// jsdom lacks what the layout and the palette use.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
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

const ok = (data: unknown) => ({ data, response: new Response(null) });

function openWorkspace(
  tabs: { kind: string; id: string }[],
  id = "two_vs_two",
) {
  sessionStorage.setItem(
    "studio.tabs:/test",
    JSON.stringify({
      tabs,
      active: tabs.length > 0 ? `${tabs[0].kind}/${tabs[0].id}` : null,
    }),
  );
  project.summary = summary;
  project.library = [
    {
      kind: "scenarios",
      id,
      name: "A battle",
      path: `content/scenarios/${id}.json`,
      problems: 0,
      playable: null,
      unplayable_reason: null,
    },
    {
      kind: "units",
      id: "fighter",
      name: "Fighter",
      path: "content/units/fighter.json",
      problems: 0,
      playable: null,
      unplayable_reason: null,
    },
  ];
  project.libraryLoaded = true;
  render(Workspace, { summary });
}

/** Makes the server answer for a scenario, with what the workspace asks besides. */
function serveScenario(data: Doc, answers: Parameters<typeof serve>[3]) {
  serve(get, put, data, answers);
  const scenario = get.getMockImplementation()!;
  get.mockImplementation(async (url: string, init?: unknown) => {
    if (url === "/api/project/revision") {
      return ok({ revision: 1, path: "/test" });
    }
    if (url === "/api/presentation") {
      return ok({ data: { format: 1 }, hash: "h", problems: [], revision: 1 });
    }
    if (url === "/api/assets") return ok([]);
    return scenario(url, init);
  });
}

beforeEach(() => {
  sessionStorage.clear();
  project.close();
  presentation.forget();
  selection.set(null);
  serveScenario(quarters, { units: quartersViews, models: { fighter } });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const properties = () =>
  screen.getByRole("complementary", { name: "Properties" });

describe("the scenario outline in the workspace", () => {
  it("shows under the library while a scenario is the active tab, and selects what a line names", async () => {
    openWorkspace([{ kind: "scenarios", id: "two_vs_two" }]);
    const outline = await screen.findByRole("navigation", {
      name: "Scenario outline",
    });
    await fireEvent.click(
      await within(outline).findByRole("button", { name: /Pippo/ }),
    );
    const properties = screen.getByRole("complementary", {
      name: "Properties",
    });
    await waitFor(() =>
      expect(
        within(properties).getByRole("region", { name: "Unit values" }),
      ).toBeTruthy(),
    );
  });

  it("brings the form of a unit chosen in the outline to Properties after a definition was picked in the library", async () => {
    openWorkspace([{ kind: "scenarios", id: "two_vs_two" }]);
    const outline = await screen.findByRole("navigation", {
      name: "Scenario outline",
    });
    const pippo = await within(outline).findByRole("button", {
      name: /Pippo/,
    });
    selection.set({ kind: "units", id: "fighter" });
    await fireEvent.click(pippo);
    expect(
      within(properties()).getByRole("region", { name: "Unit values" }),
    ).toBeTruthy();
    // The same unit again, after another pick.
    selection.set({ kind: "units", id: "fighter" });
    await fireEvent.click(pippo);
    expect(
      within(properties()).getByRole("region", { name: "Unit values" }),
    ).toBeTruthy();
  });

  it("does the same for a unit clicked on the board", async () => {
    serveScenario(skirmish, {});
    openWorkspace([{ kind: "scenarios", id: "skirmish" }], "skirmish");
    const grid = await screen.findByRole("grid", { name: "Board" });
    selection.set({ kind: "units", id: "fighter" });
    // jsdom has no layout: cells are 24 px and the board starts at the top left.
    const at = { clientX: 5 * 24 + 12, clientY: 1 * 24 + 12 };
    await fireEvent.pointerDown(grid, at);
    await fireEvent.pointerUp(grid, at);
    expect(
      within(properties()).getByRole("region", { name: "Unit values" }),
    ).toBeTruthy();
  });

  it("is not there when no scenario is open", async () => {
    openWorkspace([]);
    await screen.findByText(/Nothing is open/);
    expect(
      screen.queryByRole("navigation", { name: "Scenario outline" }),
    ).toBeNull();
  });
});
