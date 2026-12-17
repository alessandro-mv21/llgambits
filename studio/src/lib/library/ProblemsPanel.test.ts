// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import ProblemsPanel from "./ProblemsPanel.svelte";

const problems = [
  {
    path: "content/skills/fireball.json",
    kind: "skills" as const,
    id: "fireball",
    field: "effects[0].power",
    message: "Not a number",
  },
  { path: "project.json", kind: null, id: null, field: "", message: "No name" },
];

describe("ProblemsPanel", () => {
  it("lists path, field and message", () => {
    render(ProblemsPanel, {
      problems,
      error: null,
      onretry: vi.fn(),
      onopen: vi.fn(),
    });
    const row = screen.getByRole("row", { name: /fireball\.json/ });
    expect(row.textContent).toContain("effects[0].power");
    expect(row.textContent).toContain("Not a number");
  });

  it("opens the definition of a clicked row, and of the keyboard button", async () => {
    const onopen = vi.fn();
    render(ProblemsPanel, { problems, error: null, onretry: vi.fn(), onopen });
    await fireEvent.click(screen.getByRole("row", { name: /fireball\.json/ }));
    expect(onopen).toHaveBeenCalledWith(problems[0]);
    await fireEvent.click(
      screen.getByRole("button", { name: "content/skills/fireball.json" }),
    );
    expect(onopen).toHaveBeenCalledTimes(2);
  });

  it("does not open a problem of a file that is not a definition", async () => {
    const onopen = vi.fn();
    render(ProblemsPanel, { problems, error: null, onretry: vi.fn(), onopen });
    await fireEvent.click(screen.getByRole("row", { name: /project\.json/ }));
    expect(onopen).not.toHaveBeenCalled();
  });

  it("opens a problem of the presentation, which has a tab though it is no definition", async () => {
    const onopen = vi.fn();
    const mine = {
      path: "presentation.json",
      kind: null,
      id: null,
      field: "statuses.burn.colour",
      message: "bad",
    };
    render(ProblemsPanel, {
      problems: [mine],
      error: null,
      onretry: vi.fn(),
      onopen,
    });
    await fireEvent.click(
      screen.getByRole("row", { name: /presentation\.json/ }),
    );
    expect(onopen).toHaveBeenCalledWith(mine);
  });

  it("says when there are none", () => {
    render(ProblemsPanel, {
      problems: [],
      error: null,
      onretry: vi.fn(),
      onopen: vi.fn(),
    });
    expect(screen.getByText("No problems.")).toBeTruthy();
  });

  it("shows a failed load with Retry", async () => {
    const onretry = vi.fn();
    render(ProblemsPanel, {
      problems: [],
      error: new ApiError(500, { message: "It broke" }),
      onretry,
      onopen: vi.fn(),
    });
    expect(screen.getByRole("alert").textContent).toContain("It broke");
    await fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(onretry).toHaveBeenCalled();
  });
});
