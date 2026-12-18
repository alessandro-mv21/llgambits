// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import StaleNotice from "./StaleNotice.svelte";

describe("StaleNotice", () => {
  it("says the content changed, and restarts on the new one", async () => {
    const onrestart = vi.fn();
    render(StaleNotice, { onrestart, onchanges: vi.fn() });
    expect(
      screen.getByText("The content changed since this battle started"),
    ).toBeTruthy();
    await fireEvent.click(
      screen.getByRole("button", { name: "Restart on the new content" }),
    );
    expect(onrestart).toHaveBeenCalledTimes(1);
  });

  it("offers to replay the battle with the changes", async () => {
    const onchanges = vi.fn();
    render(StaleNotice, { onrestart: vi.fn(), onchanges });
    await fireEvent.click(
      screen.getByRole("button", { name: "Replay with changes" }),
    );
    expect(onchanges).toHaveBeenCalledTimes(1);
  });
});
