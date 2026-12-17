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
import {
  fighter,
  quarters,
  quartersViews,
  serve,
} from "../scenario/scenario.fixture";
import { project } from "../state/project.svelte";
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

function openWorkspace(tabs: { kind: string; id: string }[]) {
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
      id: "two_vs_two",
      name: "Close quarters",
      path: "content/scenarios/two_vs_two.json",
      problems: 0,
      playable: null,
      unplayable_reason: null,
    },
  ];
  project.libraryLoaded = true;
  render(Workspace, { summary });
}

beforeEach(() => {
  sessionStorage.clear();
  project.close();
  presentation.forget();
  serve(get, put, quarters, { units: quartersViews, models: { fighter } });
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
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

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

  it("is not there when no scenario is open", async () => {
    openWorkspace([]);
    await screen.findByText(/Nothing is open/);
    expect(
      screen.queryByRole("navigation", { name: "Scenario outline" }),
    ).toBeNull();
  });
});
