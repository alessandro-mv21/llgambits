// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/svelte";
import { describe, expect, it } from "vitest";
import HelpOverlay from "./HelpOverlay.svelte";
import { SHORTCUT_GROUPS } from "./shortcuts";

// jsdom does not implement the modal methods of <dialog>.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

describe("HelpOverlay", () => {
  it("lists the shortcuts of the battle, with what each does", () => {
    render(HelpOverlay, { open: true });
    const playing = screen.getByRole("heading", {
      name: "Playing a battle",
    }).parentElement!;
    for (const key of ["M", "1-9", "E", "Space", "Z", "Backspace"]) {
      expect(within(playing).getByText(key, { selector: "kbd" })).toBeTruthy();
    }
    expect(
      within(playing).getByText("End the turn of the unit in turn"),
    ).toBeTruthy();
  });

  it("shows a group for each part of the studio, and nothing while closed", () => {
    const { unmount } = render(HelpOverlay, { open: true });
    for (const group of SHORTCUT_GROUPS) {
      expect(screen.getByRole("heading", { name: group.title })).toBeTruthy();
    }
    unmount();
    render(HelpOverlay, { open: false });
    expect(screen.queryByRole("heading", { name: "Everywhere" })).toBeNull();
  });

  it("names each section by its heading, whatever the title says", () => {
    render(HelpOverlay, { open: true });
    for (const group of SHORTCUT_GROUPS) {
      const heading = screen.getByRole("heading", { name: group.title });
      expect(heading.id).not.toMatch(/\s/);
      expect(
        screen.getByRole("region", { name: group.title }).contains(heading),
      ).toBe(true);
    }
  });
});
