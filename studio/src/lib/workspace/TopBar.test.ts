// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ACCENTS } from "../palette";
import { accent } from "../state/theme.svelte";
import TopBar from "./TopBar.svelte";

const onsettings = vi.fn();
const onmode = vi.fn();

beforeEach(() => {
  onsettings.mockReset();
  onmode.mockReset();
  localStorage.clear();
  accent.set("vermilion");
  localStorage.clear();
  render(TopBar, {
    projectName: "demo",
    mode: "design",
    onmode,
    onsettings,
    onpalette: vi.fn(),
    onhelp: vi.fn(),
    onclose: vi.fn(),
  });
});
afterEach(() => {
  delete document.documentElement.dataset.accent;
});

describe("TopBar accent group", () => {
  it("lists one swatch per accent, labelled, with the current one checked", () => {
    const group = screen.getByRole("radiogroup", { name: "Accent" });
    const radios = screen.getAllByRole("radio");
    expect(group.contains(radios[0])).toBe(true);
    expect(radios.map((r) => r.getAttribute("aria-label"))).toEqual(
      Object.values(ACCENTS).map((a) => a.label),
    );
    expect(radios.map((r) => r.getAttribute("title"))).toEqual(
      Object.values(ACCENTS).map((a) => a.label),
    );
    expect(radios.map((r) => r.getAttribute("aria-checked"))).toEqual([
      "true",
      "false",
      "false",
      "false",
      "false",
      "false",
    ]);
  });

  it("sets and saves the accent on click", async () => {
    await fireEvent.click(screen.getByRole("radio", { name: "Teal" }));
    expect(document.documentElement.dataset.accent).toBe("teal");
    expect(localStorage.getItem("studio.accent")).toBe("teal");
    expect(screen.getByRole("radio", { name: "Teal" }).ariaChecked).toBe(
      "true",
    );
    expect(
      screen.getByRole("radio", { name: "Vermilion (default)" }).ariaChecked,
    ).toBe("false");
  });

  it("moves between swatches with the arrow keys, wrapping around", async () => {
    const first = screen.getByRole("radio", { name: "Vermilion (default)" });
    first.focus();
    await fireEvent.keyDown(first, { key: "ArrowRight" });
    const ochre = screen.getByRole("radio", { name: "Ochre" });
    expect(document.activeElement).toBe(ochre);
    expect(document.documentElement.dataset.accent).toBe("ochre");
    await fireEvent.keyDown(ochre, { key: "ArrowLeft" });
    await fireEvent.keyDown(first, { key: "ArrowLeft" });
    expect(document.documentElement.dataset.accent).toBe("graphite");
    expect(document.activeElement).toBe(
      screen.getByRole("radio", { name: "Graphite" }),
    );
  });

  it("keeps only the checked swatch in the tab order", () => {
    const tabbable = screen
      .getAllByRole("radio")
      .filter((r) => r.tabIndex === 0)
      .map((r) => r.getAttribute("aria-label"));
    expect(tabbable).toEqual(["Vermilion (default)"]);
  });
});

describe("TopBar project name", () => {
  it("is the button that opens the project settings", async () => {
    await fireEvent.click(
      screen.getByRole("button", { name: "Project settings, demo" }),
    );
    expect(onsettings).toHaveBeenCalledOnce();
  });
});

describe("TopBar mode switch", () => {
  it("marks the mode the workspace is in", () => {
    const design = screen.getByRole("button", { name: "Design" });
    const play = screen.getByRole("button", { name: "Play" });
    expect(design.getAttribute("aria-pressed")).toBe("true");
    expect(play.getAttribute("aria-pressed")).toBe("false");
  });

  it("asks for the other mode when Play or Design is pressed", async () => {
    await fireEvent.click(screen.getByRole("button", { name: "Play" }));
    expect(onmode).toHaveBeenLastCalledWith("play");
    await fireEvent.click(screen.getByRole("button", { name: "Design" }));
    expect(onmode).toHaveBeenLastCalledWith("design");
  });
});
