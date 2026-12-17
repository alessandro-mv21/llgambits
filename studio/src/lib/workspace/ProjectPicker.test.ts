// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { project } from "../state/project.svelte";
import ProjectPicker from "./ProjectPicker.svelte";

const get = vi.hoisted(() => vi.fn());
const post = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, POST: post },
}));

const ok = (data: unknown) => ({ data, response: new Response(null) });
const summary = {
  name: "Sampler",
  path: "/projects/sampler",
  revision: 1,
  seed: 1,
  team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
  counts: {},
  problems: 0,
};

beforeEach(() => {
  get.mockReset();
  post.mockReset();
  get.mockImplementation(async (url: string) => {
    if (url === "/api/projects") {
      return ok({ projects: [], recent: [], projects_dir: "/projects" });
    }
    return ok([]);
  });
  project.close();
});

describe("ProjectPicker", () => {
  it("offers nothing about a forgotten project when there is none", () => {
    render(ProjectPicker);
    expect(screen.queryByText(/may have restarted/)).toBeNull();
  });

  it("tells that the server forgot the project and reopens it on request", async () => {
    project.enter(summary);
    project.serverForgotProject();
    post.mockResolvedValue(ok(summary));
    render(ProjectPicker);
    screen.getByText("The server has no project open (it may have restarted).");
    // Never reopened by itself.
    expect(post).not.toHaveBeenCalled();

    await fireEvent.click(
      screen.getByRole("button", { name: "Reopen Sampler" }),
    );
    await waitFor(() => expect(project.phase).toBe("workspace"));
    expect(post).toHaveBeenCalledWith("/api/project/open", {
      body: { path: "/projects/sampler" },
    });
    expect(project.forgotten).toBeNull();
  });

  it("shows why reopening failed and keeps the offer", async () => {
    project.enter(summary);
    project.serverForgotProject();
    post.mockResolvedValue({
      error: { error: { message: "The folder is gone" } },
      response: new Response(null, { status: 400 }),
    });
    render(ProjectPicker);
    await fireEvent.click(
      screen.getByRole("button", { name: "Reopen Sampler" }),
    );
    await screen.findByText("The folder is gone");
    expect(project.phase).toBe("picker");
    screen.getByRole("button", { name: "Reopen Sampler" });
  });

  it("does not offer a reopen after the user closed the project", () => {
    project.enter(summary);
    project.close();
    render(ProjectPicker);
    expect(screen.queryByText(/may have restarted/)).toBeNull();
  });
});
