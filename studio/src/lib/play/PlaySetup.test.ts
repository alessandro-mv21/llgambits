// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { project, type LibraryEntry } from "../state/project.svelte";
import { battleView } from "./battle.fixture";
import { battle } from "./battle.svelte";
import PlaySetup from "./PlaySetup.svelte";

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

function scenario(id: string, extra: Partial<LibraryEntry> = {}): LibraryEntry {
  return {
    kind: "scenarios",
    id,
    path: `content/scenarios/${id}.json`,
    name: null,
    problems: 0,
    playable: true,
    unplayable_reason: null,
    ...extra,
  };
}

beforeEach(() => {
  vi.resetAllMocks();
  calls.GET.mockResolvedValue(ok(["basic"]));
  battle.forget();
  battle.controllers = [];
  project.summary = {
    name: "Test",
    path: "/test",
    revision: 1,
    seed: 5,
    team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
    counts: {},
    problems: 0,
  };
  project.library = [
    scenario("broken", {
      name: "Broken",
      playable: false,
      unplayable_reason:
        "content/skills/fireball.json: power: must be positive",
    }),
    scenario("duel", { name: "Duel" }),
    scenario("close_quarters", { name: "Close quarters" }),
  ];
});

describe("PlaySetup", () => {
  it("disables a scenario that cannot be played, with the reason", () => {
    render(PlaySetup);
    const broken = screen.getByRole("radio", { name: /Broken/ });
    expect((broken as HTMLInputElement).disabled).toBe(true);
    expect(
      screen.getByText("content/skills/fireball.json: power: must be positive"),
    ).toBeTruthy();
    expect(
      (screen.getByRole("radio", { name: /Duel/ }) as HTMLInputElement)
        .disabled,
    ).toBe(false);
  });

  it("chooses the first scenario that can be played, and the project's seed", () => {
    render(PlaySetup);
    expect(
      (
        screen.getByRole("radio", {
          name: /Duel/,
        }) as HTMLInputElement
      ).checked,
    ).toBe(true);
    expect((screen.getByLabelText("Seed") as HTMLInputElement).value).toBe("5");
  });

  it("offers Manual and the registered controllers, the opponent on the first", async () => {
    render(PlaySetup);
    await waitFor(() => expect(battle.controllers).toEqual(["basic"]));
    const player = screen.getByLabelText("Player") as HTMLSelectElement;
    const opponent = screen.getByLabelText("Opponent") as HTMLSelectElement;
    expect([...player.options].map((o) => o.value)).toEqual([
      "manual",
      "basic",
    ]);
    expect(player.value).toBe("manual");
    expect(opponent.value).toBe("basic");
  });

  it("starts the battle that was set up", async () => {
    calls.POST.mockResolvedValue(ok(battleView()));
    render(PlaySetup);
    await waitFor(() => expect(battle.controllers).toEqual(["basic"]));
    await fireEvent.click(screen.getByRole("radio", { name: /Duel/ }));
    await fireEvent.input(screen.getByLabelText("Seed"), {
      target: { value: "42" },
    });
    await fireEvent.change(screen.getByLabelText("Player"), {
      target: { value: "basic" },
    });
    await fireEvent.click(screen.getByRole("button", { name: "Start battle" }));
    await waitFor(() => expect(calls.POST).toHaveBeenCalled());
    expect(calls.POST.mock.calls[0][1].body).toEqual({
      scenario: "duel",
      seed: 42,
      controllers: { player: "basic", opponent: "basic" },
    });
  });

  it("cannot start with a seed that is not a whole number", async () => {
    render(PlaySetup);
    await fireEvent.input(screen.getByLabelText("Seed"), {
      target: { value: "1.5" },
    });
    expect(
      screen
        .getByRole("button", { name: "Start battle" })
        .getAttribute("aria-disabled"),
    ).toBe("true");
  });

  it("says so when no scenario can be played", () => {
    project.library = [
      scenario("broken", { playable: false, unplayable_reason: "no good" }),
    ];
    render(PlaySetup);
    const start = screen.getByRole("button", { name: /Start battle/ });
    expect(start.getAttribute("aria-disabled")).toBe("true");
    expect(start.title).toBe("No scenario can be played");
  });
});
