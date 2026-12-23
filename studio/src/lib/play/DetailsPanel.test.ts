// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import { battleView } from "./battle.fixture";
import { battle } from "./battle.svelte";
import DetailsPanel from "./DetailsPanel.svelte";
import type { Selection } from "./targeting";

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

const stats = [
  {
    name: "defence",
    base: 5,
    parts: [
      {
        source: "status:guard",
        name: "Guard",
        op: "add",
        value: 4,
        text: "+4 defence",
      },
    ],
    unlimited: 9,
    value: 9,
  },
  { name: "speed", base: 3, parts: [], unlimited: 3, value: 3 },
];

beforeEach(async () => {
  vi.resetAllMocks();
  calls.DELETE.mockResolvedValue(ok(undefined));
  calls.GET.mockResolvedValue(ok(stats));
  battle.forget();
  project.summary = {
    name: "Test",
    path: "/test",
    revision: 1,
    seed: 1,
    team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
    counts: {},
    problems: 0,
  };
  const view = battleView();
  view.state.board = {
    width: 4,
    height: 3,
    obstacles: [[2, 2]],
    elevation: [
      [0, 0, 0, 0],
      [0, 2, 0, 0],
      [0, 0, 0, 0],
    ],
  };
  view.state.zones = [
    { zone: "lava", name: "Lava", cell: [1, 1], turns: 2, source: "goblin" },
  ];
  view.state.units[1].statuses[0].source = "knight";
  calls.POST.mockResolvedValueOnce(ok(view));
  await battle.start({
    scenario: "close_quarters",
    seed: 7,
    controllers: { player: "manual", opponent: "basic" },
  });
});

const show = (selection: Selection) =>
  render(DetailsPanel, { view: battle.view!, selection });

describe("DetailsPanel for a unit", () => {
  it("lists its statuses with turns, charges and who applied them", () => {
    show({ kind: "unit", unit: "goblin" });
    expect(screen.getByRole("heading", { name: "Goblin" })).toBeTruthy();
    expect(screen.getByText("12/20 HP")).toBeTruthy();
    const burn = screen.getByRole("listitem", { name: /Burn/ });
    expect(burn.textContent).toMatch(/3 turns/);
    expect(burn.textContent).toMatch(/2 charges/);
    expect(burn.textContent).toMatch(/from Iron Knight/);
  });

  it("tells what each of its skills, passives and statuses does", () => {
    const view = battle.view!;
    view.state.units[0].skills = [
      {
        id: "strike",
        name: "Strike",
        summary: "Deals damage to an enemy within 1 cell.",
        description: "The knight's sword.",
      },
      { id: "wait", name: "Wait", summary: "", description: "" },
    ];
    view.state.units[0].passives = [
      {
        id: "riposte",
        name: "Riposte",
        summary: "A permanent trait with 1 reaction.",
        description: "",
      },
    ];
    show({ kind: "unit", unit: "knight" });
    expect(screen.getByRole("list", { name: "Skills" }).children.length).toBe(
      2,
    );
    const strike = screen.getByRole("listitem", { name: "Strike" });
    expect(
      [...strike.querySelectorAll("p")].map((p) => p.textContent?.trim()),
    ).toEqual([
      "Deals damage to an enemy within 1 cell.",
      "The knight's sword.",
    ]);
    expect(
      screen.getByRole("listitem", { name: "Wait" }).querySelector("p"),
    ).toBeNull();
    expect(
      screen.getByRole("listitem", { name: "Riposte" }).textContent,
    ).toMatch(/A permanent trait with 1 reaction\./);
    show({ kind: "unit", unit: "goblin" });
    const burn = screen.getByRole("listitem", { name: /Burn/ });
    expect(burn.textContent).toMatch(/A temporary condition with 1 reaction\./);
    expect(burn.textContent).toMatch(/Loses 2 HP at the start of each turn\./);
  });

  it("has no Skills or Passives heading for a unit without them", () => {
    show({ kind: "unit", unit: "goblin" });
    expect(screen.queryByRole("heading", { name: "Skills" })).toBeNull();
    expect(screen.queryByRole("heading", { name: "Passives" })).toBeNull();
  });

  it("lists its resources and the skill it is charging", () => {
    show({ kind: "unit", unit: "knight" });
    expect(screen.getByText("ap 2/3")).toBeTruthy();
    show({ kind: "unit", unit: "goblin" });
    expect(screen.getByText("Charging Fireball")).toBeTruthy();
  });

  it("asks for the statistics of the unit and lists them", async () => {
    show({ kind: "unit", unit: "goblin" });
    expect(
      await screen.findByRole("button", { name: /defence.*9/ }),
    ).toBeTruthy();
    expect(calls.GET).toHaveBeenCalledWith(
      "/api/battles/{battle_id}/units/{unit_id}/stats",
      expect.objectContaining({
        params: expect.objectContaining({
          path: { battle_id: "b1", unit_id: "goblin" },
        }),
      }),
    );
  });

  it("expands the breakdown of a statistic, and folds it again", async () => {
    show({ kind: "unit", unit: "goblin" });
    const defence = await screen.findByRole("button", { name: /defence/ });
    expect(defence.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByText(/Guard/)).toBeNull();
    await fireEvent.click(defence);
    expect(defence.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText(/Base 5/)).toBeTruthy();
    expect(screen.getByText(/Guard.*\+4 defence/)).toBeTruthy();
    await fireEvent.click(defence);
    expect(screen.queryByText(/Guard/)).toBeNull();
  });
});

describe("DetailsPanel for a cell", () => {
  it("tells the elevation and the zones on it", () => {
    show({ kind: "cell", cell: [1, 1] });
    expect(screen.getByRole("heading", { name: "Cell 1, 1" })).toBeTruthy();
    expect(screen.getByText("Elevation 2")).toBeTruthy();
    expect(screen.getByText(/Lava/).textContent).toMatch(/2 turns/);
  });

  it("tells an obstacle and a plain cell", () => {
    show({ kind: "cell", cell: [2, 2] });
    expect(screen.getByText("Obstacle")).toBeTruthy();
    show({ kind: "cell", cell: [0, 0] });
    expect(screen.getAllByText("Elevation 0").length).toBeGreaterThan(0);
  });
});
