// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import RenameDialog from "./RenameDialog.svelte";

const calls = vi.hoisted(() => ({ GET: vi.fn(), POST: vi.fn() }));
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
const refused = (status: number, message: string) => ({
  error: { error: { message } },
  response: new Response(null, { status }),
});
const file = (kind: string, id: string) => ({
  path: `content/${kind}/${id}.json`,
  kind,
  id,
});

const field = () => screen.getByLabelText("New id") as HTMLInputElement;
/** What the field says is wrong with it. */
const complaint = (input: HTMLInputElement) =>
  document.getElementById(input.getAttribute("aria-describedby") ?? "")
    ?.textContent;
const check = () => screen.getByRole("button", { name: "Check" });
const rename = () => screen.getByRole("button", { name: "Rename" });
const ref = { kind: "skills", id: "fireball" };

function setup(flush = vi.fn(async () => {})) {
  const rename = vi.fn(async () => {});
  const onclose = vi.fn();
  render(RenameDialog, { ref, flush, rename, onclose });
  return { flush, rename, onclose };
}

beforeEach(() => {
  calls.GET.mockReset();
  calls.POST.mockReset();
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
    {
      kind: "skills",
      id: "fireball",
      path: "content/skills/fireball.json",
      name: "Fireball",
      problems: 0,
      playable: null,
      unplayable_reason: null,
    },
    {
      kind: "skills",
      id: "attack",
      path: "content/skills/attack.json",
      name: null,
      problems: 0,
      playable: null,
      unplayable_reason: null,
    },
  ];
  calls.GET.mockImplementation(async () => ok([]));
});
afterEach(cleanup);

const plan = {
  files: [file("units", "goblin"), file("scenarios", "duel")],
  presentation: false,
  unreadable: [file("units", "broken")],
  unreadable_presentation: false,
  revision: 1,
};

describe("RenameDialog", () => {
  it("starts on the current id, selected", () => {
    setup();
    expect(document.activeElement).toBe(field());
    expect(field().value).toBe("fireball");
  });

  it("lists the files that change and the ones that cannot be read, from a dry run", async () => {
    setup();
    calls.POST.mockResolvedValue(ok(plan));
    await fireEvent.input(field(), { target: { value: "bolt" } });
    await fireEvent.click(check());
    await screen.findByText("content/units/goblin.json");
    expect(calls.POST).toHaveBeenCalledWith(
      "/api/content/{kind}/{content_id}/rename",
      {
        params: { path: { kind: "skills", content_id: "fireball" } },
        body: { project: "/p", new_id: "bolt", apply: false },
      },
    );
    expect(screen.getByText("content/scenarios/duel.json")).toBeTruthy();
    expect(
      screen.getByText(
        "These files name nothing the studio can read, so they keep the old id:",
      ),
    ).toBeTruthy();
    expect(screen.getByText("content/units/broken.json")).toBeTruthy();
  });

  it("lists presentation.json among the files that change, or among the unreadable ones", async () => {
    setup();
    calls.POST.mockResolvedValue(
      ok({ ...plan, files: [], unreadable: [], presentation: true }),
    );
    await fireEvent.input(field(), { target: { value: "bolt" } });
    await fireEvent.click(check());
    await screen.findByText("presentation.json");
    expect(screen.queryByText("No other file refers to it.")).toBeNull();
    expect(screen.queryByText(/name nothing the studio can read/)).toBeNull();

    calls.POST.mockResolvedValue(
      ok({
        ...plan,
        files: [],
        unreadable: [],
        unreadable_presentation: true,
      }),
    );
    await fireEvent.input(field(), { target: { value: "bolt2" } });
    await fireEvent.click(check());
    await screen.findByText(/name nothing the studio can read/);
    expect(screen.getByText("presentation.json")).toBeTruthy();
    expect(screen.getByText("No other file refers to it.")).toBeTruthy();
  });

  it("says when no other file refers to it", async () => {
    setup();
    calls.POST.mockResolvedValue(
      ok({
        files: [],
        presentation: false,
        unreadable: [],
        unreadable_presentation: false,
        revision: 1,
      }),
    );
    await fireEvent.input(field(), { target: { value: "bolt" } });
    await fireEvent.click(check());
    expect(await screen.findByText("No other file refers to it.")).toBeTruthy();
  });

  it("renames only after a check of the id that is in the field", async () => {
    const { rename: renamed } = setup();
    expect(rename().getAttribute("aria-disabled")).toBe("true");
    calls.POST.mockResolvedValue(ok(plan));
    await fireEvent.input(field(), { target: { value: "bolt" } });
    await fireEvent.click(check());
    await screen.findByText("content/units/goblin.json");
    expect(rename().getAttribute("aria-disabled")).toBeNull();
    // Another id has not been checked.
    await fireEvent.input(field(), { target: { value: "bolt_2" } });
    expect(rename().getAttribute("aria-disabled")).toBe("true");
    expect(screen.queryByText("content/units/goblin.json")).toBeNull();
    await fireEvent.input(field(), { target: { value: "bolt" } });
    await fireEvent.click(check());
    await screen.findByText("content/units/goblin.json");
    await fireEvent.click(rename());
    await vi.waitFor(() => expect(renamed).toHaveBeenCalledOnce());
    // The files the check listed go along, so that their editors are saved.
    expect(renamed).toHaveBeenCalledWith("bolt", [
      { kind: "units", id: "goblin" },
      { kind: "scenarios", id: "duel" },
    ]);
  });

  it("saves the open editor before it looks", async () => {
    const order: string[] = [];
    const flush = vi.fn(async () => void order.push("flush"));
    setup(flush);
    calls.POST.mockImplementation(async () => {
      order.push("check");
      return ok(plan);
    });
    await fireEvent.input(field(), { target: { value: "bolt" } });
    await fireEvent.click(check());
    await screen.findByText("content/units/goblin.json");
    expect(order).toEqual(["flush", "check"]);
  });

  it("does nothing when the editor cannot save, and says why", async () => {
    setup(
      vi.fn(async () => {
        throw new Error("The open editor has changes that are not saved.");
      }),
    );
    await fireEvent.input(field(), { target: { value: "bolt" } });
    await fireEvent.click(check());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("changes that are not saved");
    expect(calls.POST).not.toHaveBeenCalled();
  });

  it("says what a refused rename gives as the reason, and stays open", async () => {
    const { rename: renamed } = setup();
    renamed.mockRejectedValue(
      new Error("The open editor of Goblin has changes that are not saved."),
    );
    calls.POST.mockResolvedValue(ok(plan));
    await fireEvent.input(field(), { target: { value: "bolt" } });
    await fireEvent.click(check());
    await screen.findByText("content/units/goblin.json");
    await fireEvent.click(rename());
    expect((await screen.findByRole("alert")).textContent).toContain(
      "open editor of Goblin",
    );
  });

  it("checks the id as it is typed", async () => {
    setup();
    expect(check().getAttribute("aria-disabled")).toBe("true");
    await fireEvent.input(field(), { target: { value: "attack" } });
    expect(complaint(field())).toBe("A skill with this id exists already.");
    expect(check().getAttribute("aria-disabled")).toBe("true");
    await fireEvent.input(field(), { target: { value: "Bolt!" } });
    expect(complaint(field())).toBe(
      "Use lowercase letters, digits and underscores.",
    );
    await fireEvent.click(check());
    expect(calls.POST).not.toHaveBeenCalled();
  });

  it("says in words what the server refused", async () => {
    const { rename: renamed } = setup();
    calls.POST.mockResolvedValue(refused(409, "A skill named bolt exists"));
    await fireEvent.input(field(), { target: { value: "bolt" } });
    await fireEvent.click(check());
    expect((await screen.findByRole("alert")).textContent).toContain(
      "A skill named bolt exists",
    );
    expect(renamed).not.toHaveBeenCalled();
  });
});
