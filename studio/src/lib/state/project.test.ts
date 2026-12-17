// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "./project.svelte";

const get = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get },
}));

const summary = (revision: number) => ({
  name: "P",
  path: "/p",
  revision,
  counts: {},
  problems: 0,
});
const ok = (data: unknown) => ({ data, response: new Response(null) });

beforeEach(() => {
  get.mockReset();
  get.mockImplementation(async (url: string) =>
    ok(url === "/api/library" || url === "/api/problems" ? [] : null),
  );
  project.close();
});

describe("project.sync", () => {
  it("takes in the revision and loads the library and the problems again", async () => {
    project.summary = summary(1);
    expect(await project.sync(2)).toBe(true);
    expect(project.summary?.revision).toBe(2);
    expect(get).toHaveBeenCalledWith("/api/library");
    expect(get).toHaveBeenCalledWith("/api/problems");
  });

  it("never goes back to an older revision", async () => {
    project.summary = summary(5);
    await project.sync(3);
    expect(project.summary?.revision).toBe(5);
  });

  it("says when what it loaded was not applied, and does nothing without a project", async () => {
    expect(await project.sync(2)).toBe(false);
    expect(get).not.toHaveBeenCalled();
    project.summary = summary(1);
    get.mockRejectedValue(new Error("offline"));
    expect(await project.sync(2)).toBe(false);
  });
});
