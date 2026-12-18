// @vitest-environment jsdom
import { fireEvent, render, screen, within } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import CreditsDialog from "./CreditsDialog.svelte";
import icons from "./icons.json";

HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

const set: Record<string, { author: string }> = icons;

/** "carl-olsen" as "Carl Olsen". */
const name = (slug: string) =>
  slug.replace(
    /(^|-)([a-z])/g,
    (_, gap, letter) => `${gap && " "}${letter.toUpperCase()}`,
  );

describe("CreditsDialog", () => {
  it("names the site and the licence, with links", () => {
    render(CreditsDialog, { onclose: () => {} });
    const dialog = screen.getByRole("dialog", { name: "Credits" });
    const site = within(dialog).getByRole("link", { name: "game-icons.net" });
    expect(site.getAttribute("href")).toBe("https://game-icons.net");
    const licence = within(dialog).getByRole("link", { name: "CC BY 3.0" });
    expect(licence.getAttribute("href")).toBe(
      "https://creativecommons.org/licenses/by/3.0/",
    );
  });

  it("credits every author of the set with the icons they made", () => {
    render(CreditsDialog, { onclose: () => {} });
    const dialog = screen.getByRole("dialog", { name: "Credits" });
    const slugs = new Set(Object.values(set).map((icon) => icon.author));
    for (const slug of slugs) {
      const made = Object.keys(set).filter((n) => set[n].author === slug);
      const row = within(dialog)
        .getByText(name(slug))
        .closest("dt")?.nextElementSibling;
      expect(row?.textContent).toContain(`${made.length}`);
      expect(row?.textContent?.toLowerCase()).toContain(
        made[0].replaceAll("-", " "),
      );
    }
  });

  it("names the authors with each word capitalised", () => {
    render(CreditsDialog, { onclose: () => {} });
    const dialog = screen.getByRole("dialog", { name: "Credits" });
    expect(
      [...dialog.querySelectorAll("dt")].map((dt) => dt.textContent),
    ).toEqual([
      "Carl Olsen",
      "Delapouite",
      "Lorc",
      "Sbed",
      "Skoll",
      "Willdabeast",
    ]);
  });

  it("tells its owner when it closes", async () => {
    const onclose = vi.fn();
    render(CreditsDialog, { onclose });
    await fireEvent.click(screen.getByRole("button", { name: "Close" }));
    expect(onclose).toHaveBeenCalledOnce();
  });
});
