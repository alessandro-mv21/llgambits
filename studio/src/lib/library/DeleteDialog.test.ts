// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import DeleteDialog from "./DeleteDialog.svelte";

const calls = vi.hoisted(() => ({
  GET: vi.fn(),
  DELETE: vi.fn(),
}));
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: calls,
}));

HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

const ok = (data: unknown) => ({ data, response: new Response(null) });
const entry = (kind: "skills" | "units", id: string, name: string) => ({
  kind,
  id,
  path: `content/${kind}/${id}.json`,
  name,
  problems: 0,
  playable: null,
  unplayable_reason: null,
});
const ref = { kind: "skills", id: "fireball" };

function view(usedBy: { kind: string; id: string }[]) {
  return {
    kind: "skills",
    id: "fireball",
    path: "content/skills/fireball.json",
    text: "",
    hash: "h",
    data: {},
    summary: null,
    sentences: {},
    problems: [],
    uses: [],
    used_by: usedBy,
  };
}

function setup(usedBy: { kind: string; id: string }[] = []) {
  // A delete takes in its revision, which loads the library and the problems.
  calls.GET.mockImplementation(async (url: string) =>
    ok(url === "/api/library" || url === "/api/problems" ? [] : view(usedBy)),
  );
  const props = {
    ref,
    flush: vi.fn(async () => {}),
    ondeleted: vi.fn(),
    onopen: vi.fn(),
    onclose: vi.fn(),
  };
  render(DeleteDialog, props);
  return props;
}

beforeEach(() => {
  calls.GET.mockReset();
  calls.DELETE.mockReset();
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
  project.library = [
    entry("skills", "fireball", "Fireball"),
    entry("units", "goblin", "Goblin"),
  ];
});
afterEach(cleanup);

describe("DeleteDialog", () => {
  it("lists the users of a used definition as links, and offers no delete", async () => {
    const { onopen } = setup([{ kind: "units", id: "goblin" }]);
    const link = await screen.findByRole("button", { name: /Goblin/ });
    expect(screen.getByText(/is used by 1 content/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
    await fireEvent.click(link);
    expect(onopen).toHaveBeenCalledWith({ kind: "units", id: "goblin" });
  });

  it("confirms, then moves a definition nobody uses to the trash", async () => {
    const { ondeleted, flush } = setup();
    calls.DELETE.mockResolvedValue(
      ok({ entry: "fireball--1.json", revision: 2 }),
    );
    const button = await screen.findByRole("button", { name: "Delete" });
    await fireEvent.click(button);
    await vi.waitFor(() => expect(ondeleted).toHaveBeenCalledOnce());
    expect(flush).toHaveBeenCalledOnce();
    expect(calls.DELETE).toHaveBeenCalledWith(
      "/api/content/{kind}/{content_id}",
      {
        params: { path: { kind: "skills", content_id: "fireball" } },
        body: { project: "/p" },
      },
    );
    expect(ondeleted).toHaveBeenCalledWith(ref, "fireball--1.json");
  });

  it("opens on Cancel, so that Enter does not delete", async () => {
    setup();
    await screen.findByRole("button", { name: "Delete" });
    expect(document.activeElement).toBe(
      screen.getByRole("button", { name: "Cancel" }),
    );
  });

  it("shows the users when the server refuses because they appeared meanwhile", async () => {
    const { ondeleted } = setup();
    calls.DELETE.mockResolvedValue({
      error: {
        error: {
          message: "Fireball is used by 1 content",
          details: "units/goblin",
        },
      },
      response: new Response(null, { status: 409 }),
    });
    await fireEvent.click(
      await screen.findByRole("button", { name: "Delete" }),
    );
    expect(await screen.findByRole("button", { name: /Goblin/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
    expect(ondeleted).not.toHaveBeenCalled();
  });

  it("says in words when it cannot tell what uses the definition", async () => {
    calls.GET.mockResolvedValue({
      error: { error: { message: "No definition named fireball" } },
      response: new Response(null, { status: 404 }),
    });
    render(DeleteDialog, {
      ref,
      flush: vi.fn(),
      ondeleted: vi.fn(),
      onopen: vi.fn(),
      onclose: vi.fn(),
    });
    expect((await screen.findByRole("alert")).textContent).toContain(
      "No definition named fireball",
    );
    expect(
      screen
        .getByRole("button", { name: "Delete" })
        .getAttribute("aria-disabled"),
    ).toBe("true");
  });
});
