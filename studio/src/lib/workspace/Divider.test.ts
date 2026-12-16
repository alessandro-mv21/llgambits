// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import Divider from "./Divider.svelte";

function setup(props: { value?: number; growth?: 1 | -1 } = {}) {
  const onsize = vi.fn();
  const ontoggle = vi.fn();
  render(Divider, {
    orientation: "vertical",
    label: "Resize the left panel",
    value: 260,
    max: 400,
    growth: 1,
    onsize,
    ontoggle,
    ...props,
  });
  return { onsize, ontoggle, divider: screen.getByRole("separator") };
}

describe("Divider", () => {
  it("describes the panel it resizes", () => {
    const { divider } = setup();
    expect(divider.getAttribute("aria-orientation")).toBe("vertical");
    expect(divider.getAttribute("aria-valuenow")).toBe("260");
    expect(divider.getAttribute("aria-valuemin")).toBe("0");
    expect(divider.getAttribute("aria-valuemax")).toBe("400");
    expect(divider.tabIndex).toBe(0);
  });

  it("moves 16 px per arrow key", async () => {
    const { divider, onsize } = setup();
    await fireEvent.keyDown(divider, { key: "ArrowRight" });
    expect(onsize).toHaveBeenLastCalledWith(276);
    await fireEvent.keyDown(divider, { key: "ArrowLeft" });
    expect(onsize).toHaveBeenLastCalledWith(244);
  });

  it("grows a panel on the other side when the arrow points away from it", async () => {
    const { divider, onsize } = setup({ growth: -1 });
    await fireEvent.keyDown(divider, { key: "ArrowLeft" });
    expect(onsize).toHaveBeenLastCalledWith(276);
  });

  it("ignores the arrows across its axis", async () => {
    const { divider, onsize } = setup();
    await fireEvent.keyDown(divider, { key: "ArrowUp" });
    expect(onsize).not.toHaveBeenCalled();
  });

  it("toggles on Enter and on double click", async () => {
    const { divider, ontoggle } = setup();
    await fireEvent.keyDown(divider, { key: "Enter" });
    await fireEvent.dblClick(divider);
    expect(ontoggle).toHaveBeenCalledTimes(2);
  });

  it("does not resize while collapsed", async () => {
    const { divider, onsize } = setup({ value: 0 });
    await fireEvent.keyDown(divider, { key: "ArrowRight" });
    expect(onsize).not.toHaveBeenCalled();
  });
});
