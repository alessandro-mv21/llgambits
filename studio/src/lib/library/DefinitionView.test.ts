// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import DefinitionView from "./DefinitionView.svelte";

const get = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get },
}));

const text = [
  "{",
  '  "id": "fireball",',
  '  "effects": [',
  '    {"effect": {"power": "x"}}',
  "  ]",
  "}",
].join("\n");

function answer(problems: { field: string; message: string }[]) {
  get.mockResolvedValue({
    data: {
      kind: "skills",
      id: "fireball",
      path: "content/skills/fireball.json",
      text,
      data: null,
      problems: problems.map((p) => ({
        ...p,
        path: "content/skills/fireball.json",
        kind: "skills",
        id: "fireball",
      })),
      uses: [],
      used_by: [],
    },
    response: new Response(null, { status: 200 }),
  });
}

const tab = { kind: "skills" as const, id: "fireball" };
const entry = {
  ...tab,
  path: "content/skills/fireball.json",
  name: "Fireball",
  problems: 1,
  playable: null,
  unplayable_reason: null,
};

beforeEach(() => {
  get.mockReset();
  project.library = [];
});

describe("DefinitionView", () => {
  const scenario = {
    kind: "scenarios" as const,
    id: "duel",
    path: "content/scenarios/duel.json",
    name: "Duel",
    problems: 0,
    playable: false,
    unplayable_reason:
      "content/skills/fireball.json: effects[0].power: Not a number",
  };

  it("says in words why a scenario is unplayable, and links the file", async () => {
    answer([]);
    project.library = [{ ...entry, problems: 1 }, scenario];
    const onopen = vi.fn();
    render(DefinitionView, {
      tab: { kind: "scenarios", id: "duel" },
      entry: scenario,
      revision: 1,
      reveal: null,
      onrevealed: vi.fn(),
      onopen,
    });
    const why = screen.getByText("Unplayable:").parentElement!;
    expect(why.textContent?.replace(/\s+/g, " ")).toContain(
      "Unplayable: content/skills/fireball.json: effects[0].power: Not a number",
    );
    await fireEvent.click(
      screen.getByRole("button", { name: "content/skills/fireball.json" }),
    );
    expect(onopen).toHaveBeenCalledWith({ kind: "skills", id: "fireball" });
  });

  it("shows a reason that names no file as plain text", () => {
    answer([]);
    const plain = { ...scenario, unplayable_reason: "project.json: broken" };
    project.library = [plain];
    render(DefinitionView, {
      tab: { kind: "scenarios", id: "duel" },
      entry: plain,
      revision: 1,
      reveal: null,
      onrevealed: vi.fn(),
    });
    expect(
      screen.getByText("Unplayable:").parentElement?.textContent,
    ).toContain("project.json: broken");
    expect(screen.queryByRole("button", { name: /project.json/ })).toBeNull();
  });

  it("does not link the scenario's own file, and says nothing for a playable one", () => {
    answer([]);
    const own = {
      ...scenario,
      unplayable_reason: "content/scenarios/duel.json: name: Required",
    };
    project.library = [own];
    const { unmount } = render(DefinitionView, {
      tab: { kind: "scenarios", id: "duel" },
      entry: own,
      revision: 1,
      reveal: null,
      onrevealed: vi.fn(),
    });
    expect(screen.getByText("Unplayable:")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /duel.json/ })).toBeNull();
    unmount();
    render(DefinitionView, {
      tab: { kind: "scenarios", id: "duel" },
      entry: { ...scenario, playable: true, unplayable_reason: null },
      revision: 1,
      reveal: null,
      onrevealed: vi.fn(),
    });
    expect(screen.queryByText("Unplayable:")).toBeNull();
  });

  it("shows the header, the note and the numbered text", async () => {
    answer([]);
    render(DefinitionView, {
      tab,
      entry,
      revision: 1,
      reveal: null,
      onrevealed: vi.fn(),
    });
    expect(screen.getByRole("heading", { name: "Fireball" })).toBeTruthy();
    expect(screen.getByText("content/skills/fireball.json")).toBeTruthy();
    const region = await screen.findByRole("region", { name: "File text" });
    expect(screen.getByText("Editing comes in the next version.")).toBeTruthy();
    expect(region.querySelectorAll(".line")).toHaveLength(6);
    expect(region.querySelector('[data-line="4"] .no')?.textContent).toBe("4");
  });

  it("marks the line of a field with a problem", async () => {
    answer([{ field: "effects[0].effect.power", message: "Not a number" }]);
    render(DefinitionView, {
      tab,
      entry,
      revision: 1,
      reveal: null,
      onrevealed: vi.fn(),
    });
    const region = await screen.findByRole("region", { name: "File text" });
    const flagged = region.querySelectorAll(".flagged");
    expect(flagged).toHaveLength(1);
    expect(flagged[0].getAttribute("data-line")).toBe("4");
    expect(flagged[0].textContent).toContain("Problem: Not a number");
  });

  it("leaves a field it cannot find unmarked", async () => {
    answer([{ field: "nowhere", message: "Odd" }]);
    render(DefinitionView, {
      tab,
      entry,
      revision: 1,
      reveal: null,
      onrevealed: vi.fn(),
    });
    const region = await screen.findByRole("region", { name: "File text" });
    expect(region.querySelectorAll(".flagged")).toHaveLength(0);
    expect(screen.getByText("Odd")).toBeTruthy();
  });

  it("scrolls to and highlights the revealed field, once", async () => {
    answer([{ field: "effects[0].effect.power", message: "Not a number" }]);
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    const onrevealed = vi.fn();
    render(DefinitionView, {
      tab,
      entry,
      revision: 1,
      reveal: { key: "skills/fireball", field: "effects[0].effect.power" },
      onrevealed,
    });
    const region = await screen.findByRole("region", { name: "File text" });
    await waitFor(() =>
      expect(region.querySelector(".current")?.getAttribute("data-line")).toBe(
        "4",
      ),
    );
    expect(scroll).toHaveBeenCalledOnce();
    expect(onrevealed).toHaveBeenCalledOnce();
  });

  it("ignores a reveal meant for another definition", async () => {
    answer([]);
    const onrevealed = vi.fn();
    render(DefinitionView, {
      tab,
      entry,
      revision: 1,
      reveal: { key: "skills/other", field: "id" },
      onrevealed,
    });
    await screen.findByRole("region", { name: "File text" });
    expect(onrevealed).not.toHaveBeenCalled();
  });

  it("shows why the definition could not be loaded, with Retry", async () => {
    get.mockResolvedValue({
      error: {
        error: {
          message: 'No skill named "fireball"',
          path: null,
          field: null,
          details: null,
        },
      },
      response: new Response(null, { status: 404 }),
    });
    render(DefinitionView, {
      tab,
      entry: undefined,
      revision: 1,
      reveal: null,
      onrevealed: vi.fn(),
    });
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByText('No skill named "fireball"')).toBeTruthy();
    expect(screen.getByRole("button", { name: "Retry" })).toBeTruthy();
  });

  it("loads again when the revision changes", async () => {
    answer([]);
    const { rerender } = render(DefinitionView, {
      tab,
      entry,
      revision: 1,
      reveal: null,
      onrevealed: vi.fn(),
    });
    await screen.findByRole("region", { name: "File text" });
    expect(get).toHaveBeenCalledTimes(1);
    await rerender({
      tab,
      entry,
      revision: 2,
      reveal: null,
      onrevealed: vi.fn(),
    });
    await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
  });
});
