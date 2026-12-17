// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import NewDialog from "./NewDialog.svelte";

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
const entry = (id: string) => ({
  kind: "skills" as const,
  id,
  path: `content/skills/${id}.json`,
  name: null,
  problems: 0,
  playable: null,
  unplayable_reason: null,
});

const name = () => screen.getByLabelText("Name") as HTMLInputElement;
const id = () => screen.getByLabelText("Id") as HTMLInputElement;
/** What the field says is wrong with it. */
const complaint = (input: HTMLInputElement) =>
  document.getElementById(input.getAttribute("aria-describedby") ?? "")
    ?.textContent;
const create = () => screen.getByRole("button", { name: "Create" });

function setup() {
  const oncreated = vi.fn();
  const onclose = vi.fn();
  render(NewDialog, { kind: "skills", oncreated, onclose });
  return { oncreated, onclose };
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
  project.library = [entry("fire")];
  calls.GET.mockImplementation(async () => ok([]));
});
afterEach(cleanup);

describe("NewDialog", () => {
  it("opens on the name field", () => {
    setup();
    expect(document.activeElement).toBe(name());
    expect(screen.getByRole("dialog", { name: "New skill" })).toBeTruthy();
  });

  it("shows the id as it will be, avoiding the ids the library has", async () => {
    setup();
    await fireEvent.input(name(), { target: { value: "Fire Bolt!" } });
    expect(id().value).toBe("fire_bolt");
    await fireEvent.input(name(), { target: { value: "Fire" } });
    expect(id().value).toBe("fire_2");
  });

  it("keeps an id the designer typed when the name changes", async () => {
    setup();
    await fireEvent.input(name(), { target: { value: "Fire" } });
    await fireEvent.input(id(), { target: { value: "bolt" } });
    await fireEvent.input(name(), { target: { value: "Flame" } });
    expect(id().value).toBe("bolt");
  });

  it("checks the id against the library as it is typed", async () => {
    setup();
    await fireEvent.input(name(), { target: { value: "Fire" } });
    await fireEvent.input(id(), { target: { value: "fire" } });
    expect(complaint(id())).toBe("A skill with this id exists already.");
    expect(create().getAttribute("aria-disabled")).toBe("true");
    await fireEvent.input(id(), { target: { value: "Fire Bolt" } });
    expect(complaint(id())).toBe(
      "Use lowercase letters, digits and underscores.",
    );
    expect(create().getAttribute("aria-disabled")).toBe("true");
  });

  it("cannot create without a name", async () => {
    setup();
    expect(create().getAttribute("aria-disabled")).toBe("true");
    await fireEvent.click(create());
    expect(calls.POST).not.toHaveBeenCalled();
  });

  it("creates the definition and hands it over", async () => {
    const { oncreated } = setup();
    calls.POST.mockResolvedValue(
      ok({ kind: "skills", id: "fire_bolt", revision: 2 }),
    );
    await fireEvent.input(name(), { target: { value: "Fire Bolt!" } });
    await fireEvent.click(create());
    await vi.waitFor(() => expect(oncreated).toHaveBeenCalledOnce());
    expect(calls.POST).toHaveBeenCalledWith("/api/content/{kind}", {
      params: { path: { kind: "skills" } },
      body: { project: "/p", name: "Fire Bolt!", id: "fire_bolt" },
    });
    expect(oncreated).toHaveBeenCalledWith({ kind: "skills", id: "fire_bolt" });
  });

  it("says in words what the server refused, and stays open", async () => {
    const { oncreated, onclose } = setup();
    calls.POST.mockResolvedValue(
      refused(409, "A skill named fire_bolt exists already"),
    );
    await fireEvent.input(name(), { target: { value: "Fire Bolt" } });
    await fireEvent.click(create());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(
      "A skill named fire_bolt exists already",
    );
    expect(oncreated).not.toHaveBeenCalled();
    expect(onclose).not.toHaveBeenCalled();
  });

  it("closes on Cancel and says so", async () => {
    const { onclose } = setup();
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onclose).toHaveBeenCalledOnce();
  });
});
