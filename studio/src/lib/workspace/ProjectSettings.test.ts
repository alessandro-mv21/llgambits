// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { defaultToken } from "../presentation/look";
import LookPreview from "../presentation/LookPreview.svelte";
import { project } from "../state/project.svelte";
import ProjectSettings from "./ProjectSettings.svelte";

const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { PUT: put },
}));

// jsdom lacks the dialog's methods.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

const summary = {
  name: "Test",
  path: "/test",
  revision: 1,
  seed: 7,
  team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
  counts: {},
  problems: 0,
};

const ok = (data: unknown) => ({ data, response: new Response(null) });

beforeEach(() => {
  project.close();
  project.summary = { ...summary };
  put.mockReset();
  put.mockImplementation(
    async (
      _url: string,
      init: { body: Pick<typeof summary, "name" | "seed" | "team_colours"> },
    ) =>
      ok({
        ...summary,
        name: init.body.name,
        seed: init.body.seed,
        team_colours: init.body.team_colours,
        revision: 2,
      }),
  );
});

afterEach(cleanup);

const hex = (label: string) =>
  screen.getByLabelText(`${label} colour, as hex`) as HTMLInputElement;
const type = async (field: HTMLElement, value: string) => {
  await fireEvent.input(field, { target: { value } });
  await fireEvent.change(field);
};

describe("the project settings", () => {
  it("start from the project and save the name, the seed and the team colours with one call", async () => {
    const onclose = vi.fn();
    render(ProjectSettings, { onclose });
    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe(
      "Test",
    );
    expect((screen.getByLabelText("Seed") as HTMLInputElement).value).toBe("7");
    expect(hex("Player").value).toBe("#2f7fd0");
    await type(screen.getByLabelText("Name"), "Renamed");
    await type(screen.getByLabelText("Seed"), "42");
    await type(hex("Player"), "#112233");
    await type(hex("Opponent"), "#ABCDEF");
    expect(put).not.toHaveBeenCalled();
    await fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(onclose).toHaveBeenCalled());
    expect(put).toHaveBeenCalledOnce();
    expect(put.mock.calls[0][0]).toBe("/api/project/settings");
    expect(put.mock.calls[0][1].body).toEqual({
      project: "/test",
      name: "Renamed",
      seed: 42,
      team_colours: { player: "#112233", opponent: "#abcdef" },
    });
    expect(project.summary).toMatchObject({ name: "Renamed", seed: 42 });
  });

  it("change the rings of the board's tokens once saved, and not before", async () => {
    const look = defaultToken({ id: "knight", name: "Knight" }, 0);
    render(LookPreview, { resolved: { kind: "token", look }, label: "Knight" });
    const ring = () =>
      document.querySelector('[data-part="ring"]')?.getAttribute("stroke");
    expect(ring()).toBe("#2f7fd0");
    render(ProjectSettings, { onclose: vi.fn() });
    await type(hex("Player"), "#112233");
    expect(ring()).toBe("#2f7fd0");
    await fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(ring()).toBe("#112233"));
  });

  it("do not save a seed that is not a whole number, or an empty name", async () => {
    render(ProjectSettings, { onclose: vi.fn() });
    await type(screen.getByLabelText("Seed"), "1.5");
    expect(screen.getByText("Use a whole number.")).toBeTruthy();
    const save = screen.getByRole("button", { name: "Save" });
    expect((save as HTMLButtonElement).disabled).toBe(true);
    await type(screen.getByLabelText("Seed"), "-3");
    expect((save as HTMLButtonElement).disabled).toBe(false);
    await type(screen.getByLabelText("Name"), "  ");
    expect(screen.getByText("Give the project a name.")).toBeTruthy();
    expect((save as HTMLButtonElement).disabled).toBe(true);
    expect(put).not.toHaveBeenCalled();
  });

  it("say why the server refused, and stay open with the edits", async () => {
    put.mockResolvedValue({
      error: { error: { message: "Another project is open: other" } },
      response: new Response(null, { status: 409 }),
    });
    const onclose = vi.fn();
    render(ProjectSettings, { onclose });
    await type(screen.getByLabelText("Name"), "Renamed");
    await fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "Another project is open: other",
    );
    expect(onclose).not.toHaveBeenCalled();
    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe(
      "Renamed",
    );
    expect(project.summary?.name).toBe("Test");
  });

  it("change nothing on Cancel", async () => {
    const onclose = vi.fn();
    render(ProjectSettings, { onclose });
    await type(screen.getByLabelText("Name"), "Renamed");
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(onclose).toHaveBeenCalled());
    expect(put).not.toHaveBeenCalled();
  });

  it("does not save the colour as it was when Enter is pressed in a hex field that holds none", async () => {
    const onclose = vi.fn();
    render(ProjectSettings, { onclose });
    const field = hex("Player");
    await fireEvent.input(field, { target: { value: "#12" } });
    const submitted = await fireEvent.keyDown(field, { key: "Enter" });
    // The form around the field never sees the Enter.
    expect(submitted).toBe(false);
    expect(
      screen.getByText("Use six hex digits, such as #2f7fd0."),
    ).toBeTruthy();
    expect(put).not.toHaveBeenCalled();
    expect(onclose).not.toHaveBeenCalled();
  });
});
