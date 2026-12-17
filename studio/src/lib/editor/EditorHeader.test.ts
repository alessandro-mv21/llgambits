// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Kind } from "../kinds";
import { presentation } from "../presentation/presentation.svelte";
import { project } from "../state/project.svelte";
import { EditorState } from "./editor.svelte";
import EditorHeader from "./EditorHeader.svelte";

const get = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: vi.fn() },
}));

const entry = (kind: Kind, id: string, extra = {}) => ({
  kind,
  id,
  path: `content/${kind}/${id}.json`,
  name: null,
  problems: 0,
  playable: null,
  unplayable_reason: null,
  ...extra,
});

function viewOf(kind: string, id: string, extra = {}) {
  return {
    kind,
    id,
    path: `content/${kind}/${id}.json`,
    text: "{}",
    hash: "h",
    data: { format: 2, id, name: "Duel", description: "A fight to the end." },
    summary: "A duel.",
    sentences: {},
    problems: [],
    uses: [],
    used_by: [],
    ...extra,
  };
}

async function header(
  kind: "scenarios" | "skills" | "units" | "statuses" | "zones",
  id: string,
  extra = {},
  props: {
    onopen?: () => void;
    onrename?: () => void;
    oneditlook?: () => void;
  } = {},
) {
  get.mockResolvedValue({
    data: viewOf(kind, id, extra),
    response: new Response(null),
  });
  const editor = new EditorState({ kind, id });
  await vi.waitFor(() => expect(editor.phase).toBe("ready"));
  render(EditorHeader, { editor, onopen: vi.fn(), ...props });
  return editor;
}

beforeEach(() => {
  get.mockReset();
  project.close();
  project.library = [];
  presentation.forget();
});

describe("EditorHeader", () => {
  it("shows the name, the id, the description and the summary", async () => {
    await header("scenarios", "duel");
    expect(
      screen.getByRole("heading", { level: 2, name: "Duel" }),
    ).toBeTruthy();
    expect(screen.getByText("duel")).toBeTruthy();
    expect(screen.getByText("content/scenarios/duel.json")).toBeTruthy();
    expect(screen.getByText("A fight to the end.")).toBeTruthy();
    expect(screen.getByText("A duel.")).toBeTruthy();
    expect(screen.getByText("Saved")).toBeTruthy();
  });

  it("says the definition is incomplete when there is no summary", async () => {
    await header("scenarios", "duel", { summary: null });
    expect(screen.getByText(/No summary yet/)).toBeTruthy();
  });

  it("has no Rename button unless it is told what renaming does", async () => {
    await header("scenarios", "duel");
    expect(screen.queryByRole("button", { name: "Rename" })).toBeNull();
  });

  it("starts renaming from the Rename button", async () => {
    const onrename = vi.fn();
    await header("scenarios", "duel", {}, { onrename });
    await fireEvent.click(screen.getByRole("button", { name: "Rename" }));
    expect(onrename).toHaveBeenCalledOnce();
  });

  it("links the definitions that use this one, by name", async () => {
    project.library = [entry("scenarios", "arena", { name: "The arena" })];
    const onopen = vi.fn();
    await header(
      "skills",
      "fireball",
      { used_by: [{ kind: "scenarios", id: "arena" }] },
      { onopen },
    );
    await fireEvent.click(screen.getByRole("button", { name: /The arena/ }));
    expect(onopen).toHaveBeenCalledWith({ kind: "scenarios", id: "arena" });
  });

  it("says nothing uses a definition that nothing names", async () => {
    await header("skills", "fireball");
    expect(screen.getByText("nothing")).toBeTruthy();
  });

  describe("an unplayable scenario", () => {
    const scenario = entry("scenarios", "duel", {
      name: "Duel",
      playable: false,
      unplayable_reason:
        "content/skills/fireball.json: effects[0].power: Not a number",
    });

    it("says in words why, and links the file", async () => {
      project.library = [entry("skills", "fireball"), scenario];
      const onopen = vi.fn();
      await header("scenarios", "duel", {}, { onopen });
      const why = screen.getByText("Unplayable:").parentElement!;
      expect(why.textContent?.replace(/\s+/g, " ")).toContain(
        "Unplayable: content/skills/fireball.json: effects[0].power: Not a number",
      );
      await fireEvent.click(
        screen.getByRole("button", { name: "content/skills/fireball.json" }),
      );
      expect(onopen).toHaveBeenCalledWith({ kind: "skills", id: "fireball" });
    });

    it("shows a reason that names no file as plain text", async () => {
      project.library = [
        { ...scenario, unplayable_reason: "project.json: broken" },
      ];
      await header("scenarios", "duel");
      expect(
        screen.getByText("Unplayable:").parentElement?.textContent,
      ).toContain("project.json: broken");
      expect(screen.queryByRole("button", { name: /project.json/ })).toBeNull();
    });

    it("does not link the scenario's own file, and says nothing for a playable one", async () => {
      project.library = [
        {
          ...scenario,
          unplayable_reason: "content/scenarios/duel.json: name: Required",
        },
      ];
      await header("scenarios", "duel");
      expect(screen.getByText("Unplayable:")).toBeTruthy();
      expect(screen.queryByRole("button", { name: /duel.json/ })).toBeNull();
    });

    it("says nothing for a playable scenario", async () => {
      project.library = [
        { ...scenario, playable: true, unplayable_reason: null },
      ];
      await header("scenarios", "duel");
      expect(screen.queryByText("Unplayable:")).toBeNull();
    });
  });

  it("shows how a status is drawn, with Edit look, as the presentation says", async () => {
    presentation.file = {
      format: 1,
      statuses: { burn: { colour: "#112233", label: "BRN" } },
    };
    const oneditlook = vi.fn();
    await header("statuses", "burn", {}, { oneditlook });
    expect(screen.getByRole("img", { name: "Duel" }).textContent).toContain(
      "BRN",
    );
    await fireEvent.click(screen.getByRole("button", { name: "Edit look" }));
    expect(oneditlook).toHaveBeenCalledOnce();
  });

  it("draws a unit model as a token and a zone as its cell", async () => {
    await header("units", "knight", {}, { oneditlook: vi.fn() });
    expect(
      screen
        .getByRole("img", { name: "Duel" })
        .querySelector('[data-part="body"]'),
    ).toBeTruthy();
    await header("zones", "lava", {}, { oneditlook: vi.fn() });
    expect(
      screen
        .getAllByRole("img", { name: "Duel" })
        .some((img) => img.tagName === "svg"),
    ).toBe(true);
  });

  it("has no look for what is not drawn, or when it cannot open one", async () => {
    await header("skills", "fireball", {}, { oneditlook: vi.fn() });
    expect(screen.queryByRole("button", { name: "Edit look" })).toBeNull();
    await header("statuses", "burn");
    expect(screen.queryByRole("button", { name: "Edit look" })).toBeNull();
  });
});
