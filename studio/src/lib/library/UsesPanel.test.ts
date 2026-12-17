// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { LibraryEntry } from "../state/project.svelte";
import { tabKey } from "../state/tabs.svelte";
import UsesPanel from "./UsesPanel.svelte";

const get = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get },
}));

const entry = (id: string, problems: number): LibraryEntry => ({
  kind: "skills",
  id,
  name: null,
  path: `content/skills/${id}.json`,
  problems,
  playable: null,
  unplayable_reason: null,
});
const entries = new Map(
  [entry("attack", 0), entry("fireball", 2), entry("burn", 1)].map((item) => [
    tabKey(item),
    item,
  ]),
);

afterEach(cleanup);

function show(onopen = vi.fn()) {
  get.mockResolvedValue({
    data: {
      uses: [
        { kind: "skills", id: "attack" },
        { kind: "skills", id: "fireball" },
      ],
      used_by: [{ kind: "skills", id: "burn" }],
    },
    response: new Response(null),
  });
  render(UsesPanel, {
    selected: { kind: "skills", id: "meteor" },
    entries,
    revision: 1,
    onopen,
  });
  return onopen;
}

describe("UsesPanel", () => {
  it("marks a definition that has problems with their count, and not one that has none", async () => {
    show();
    const uses = await screen.findByRole("region", { name: "Uses" });
    expect(within(uses).getByText("2 problems")).toBeTruthy();
    const attack = within(uses).getByRole("button", { name: /attack/ });
    expect(attack.textContent).not.toMatch(/problem/);
  });

  it("says one problem in the singular, in what uses the definition too", async () => {
    show();
    const usedBy = await screen.findByRole("region", { name: "Used by" });
    expect(within(usedBy).getByText("1 problem")).toBeTruthy();
  });

  it("opens the definition that a marked line names", async () => {
    const onopen = show();
    const uses = await screen.findByRole("region", { name: "Uses" });
    await waitFor(() =>
      expect(within(uses).getAllByRole("button")).toHaveLength(2),
    );
    await fireEvent.click(
      within(uses).getByRole("button", { name: /fireball/ }),
    );
    expect(onopen).toHaveBeenCalledWith({ kind: "skills", id: "fireball" });
  });
});
