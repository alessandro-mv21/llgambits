// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import TrashPanel from "./TrashPanel.svelte";

const get = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get },
}));

const ok = (data: unknown) => ({ data, response: new Response(null) });
const item = (entry: string, id: string, name: string | null) => ({
  entry,
  kind: "skills",
  id,
  name,
  deleted_at: "2026-12-16T10:30:00Z",
});

beforeEach(() => get.mockReset());
afterEach(cleanup);

describe("TrashPanel", () => {
  it("lists what was deleted, with its kind, name and time", async () => {
    get.mockResolvedValue(
      ok([
        item("fireball--1.json", "fireball", "Fireball"),
        item("a--2.json", "a", null),
      ]),
    );
    render(TrashPanel, { revision: 1, onrestore: vi.fn() });
    const rows = await screen.findAllByRole("row");
    expect(rows).toHaveLength(3);
    expect(rows[1].textContent).toContain("skill");
    expect(rows[1].textContent).toContain("Fireball");
    expect(rows[1].querySelector("time")?.getAttribute("datetime")).toBe(
      "2026-12-16T10:30:00Z",
    );
    // A definition with no name is listed by its id.
    expect(rows[2].textContent).toContain("a");
  });

  it("restores the entry the button is on", async () => {
    get.mockResolvedValue(
      ok([item("fireball--1.json", "fireball", "Fireball")]),
    );
    const onrestore = vi.fn();
    render(TrashPanel, { revision: 1, onrestore });
    await fireEvent.click(
      await screen.findByRole("button", { name: "Restore Fireball" }),
    );
    expect(onrestore).toHaveBeenCalledWith(
      expect.objectContaining({ entry: "fireball--1.json" }),
    );
  });

  it("says when the trash is empty, and loads again when the revision changes", async () => {
    get.mockResolvedValue(ok([]));
    const view = render(TrashPanel, { revision: 1, onrestore: vi.fn() });
    expect(await screen.findByText("The trash is empty.")).toBeTruthy();
    get.mockResolvedValue(ok([item("a--1.json", "a", "A")]));
    await view.rerender({ revision: 2 });
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Restore A" })).toBeTruthy(),
    );
  });

  it("says in words why the trash could not be read, and retries", async () => {
    get.mockResolvedValue({
      error: { error: { message: "The trash cannot be read" } },
      response: new Response(null, { status: 500 }),
    });
    render(TrashPanel, { revision: 1, onrestore: vi.fn() });
    expect((await screen.findByRole("alert")).textContent).toContain(
      "The trash cannot be read",
    );
    get.mockResolvedValue(ok([]));
    await fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("The trash is empty.")).toBeTruthy();
  });
});
