// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import SaveReplayDialog from "./SaveReplayDialog.svelte";

const calls = vi.hoisted(() => ({ PUT: vi.fn() }));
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
const battle = { id: "b1", scenario: "close_quarters", seed: 7 };

beforeEach(() => {
  vi.resetAllMocks();
  project.summary = {
    name: "Test",
    path: "/test",
    revision: 1,
    seed: 1,
    team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
    counts: {},
    problems: 0,
  };
});
afterEach(cleanup);

describe("SaveReplayDialog", () => {
  it("proposes the scenario and the seed as the name, and saves", async () => {
    const onsaved = vi.fn();
    calls.PUT.mockResolvedValue(ok({ name: "close_quarters_7" }));
    render(SaveReplayDialog, { battle, onsaved, onclose: vi.fn() });
    const name = screen.getByLabelText("Name") as HTMLInputElement;
    expect(name.value).toBe("close_quarters_7");
    await fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() =>
      expect(onsaved).toHaveBeenCalledWith("close_quarters_7"),
    );
    expect(calls.PUT).toHaveBeenCalledWith("/api/replays/{name}", {
      params: {
        path: { name: "close_quarters_7" },
        query: { project: "/test", replace: false },
      },
      body: { battle: "b1" },
    });
  });

  it("refuses a name that is not an id before asking the server", async () => {
    render(SaveReplayDialog, { battle, onsaved: vi.fn(), onclose: vi.fn() });
    await fireEvent.input(screen.getByLabelText("Name"), {
      target: { value: "Close Quarters" },
    });
    expect(
      screen.getAllByText("Use lowercase letters, digits and underscores.")
        .length,
    ).toBeGreaterThan(0);
    expect(
      screen
        .getByRole("button", { name: "Save" })
        .getAttribute("aria-disabled"),
    ).toBe("true");
  });

  it("refuses a name longer than 64 characters, as the server does", async () => {
    render(SaveReplayDialog, { battle, onsaved: vi.fn(), onclose: vi.fn() });
    const name = screen.getByLabelText("Name");
    await fireEvent.input(name, { target: { value: "a".repeat(65) } });
    expect(
      screen.getAllByText("Use at most 64 characters.").length,
    ).toBeGreaterThan(0);
    expect(
      screen
        .getByRole("button", { name: "Save" })
        .getAttribute("aria-disabled"),
    ).toBe("true");
    await fireEvent.input(name, { target: { value: "a".repeat(64) } });
    expect(screen.queryByText("Use at most 64 characters.")).toBeNull();
  });

  it("offers Replace when the name exists, and replaces", async () => {
    const onsaved = vi.fn();
    calls.PUT.mockResolvedValueOnce({
      error: { error: { message: "close_quarters_7 already exists" } },
      response: new Response(null, { status: 409 }),
    });
    render(SaveReplayDialog, { battle, onsaved, onclose: vi.fn() });
    await fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "already exists",
    );
    expect(onsaved).not.toHaveBeenCalled();
    calls.PUT.mockResolvedValueOnce(ok({ name: "close_quarters_7" }));
    await fireEvent.click(screen.getByRole("button", { name: "Replace" }));
    await waitFor(() =>
      expect(onsaved).toHaveBeenCalledWith("close_quarters_7"),
    );
    expect(calls.PUT).toHaveBeenLastCalledWith("/api/replays/{name}", {
      params: {
        path: { name: "close_quarters_7" },
        query: { project: "/test", replace: true },
      },
      body: { battle: "b1" },
    });
  });

  it("takes the offer back when the name changes", async () => {
    calls.PUT.mockResolvedValueOnce({
      error: { error: { message: "x already exists" } },
      response: new Response(null, { status: 409 }),
    });
    render(SaveReplayDialog, { battle, onsaved: vi.fn(), onclose: vi.fn() });
    await fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByRole("button", { name: "Replace" });
    await fireEvent.input(screen.getByLabelText("Name"), {
      target: { value: "other" },
    });
    expect(screen.queryByRole("button", { name: "Replace" })).toBeNull();
  });
});
