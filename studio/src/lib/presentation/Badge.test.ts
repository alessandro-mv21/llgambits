// @vitest-environment jsdom
import { render } from "@testing-library/svelte";
import { describe, expect, it } from "vitest";
import Badge from "./Badge.svelte";
import icons from "./icons.json";

const icon = Object.keys(icons)[0];
const look = { colour: "#b8321c", label: "BUR", icon: null };

/** Renders a badge and gives its element. */
function badge(props: Parameters<typeof render<typeof Badge>>[1]) {
  const { container } = render(Badge, props);
  return container.firstElementChild as HTMLElement;
}

describe("Badge", () => {
  it("writes the label on the colour, in the ink that reads on it", () => {
    const element = badge({ look });
    expect(element.textContent?.trim()).toBe("BUR");
    expect(element.style.backgroundColor).toBe("rgb(184, 50, 28)");
    expect(element.style.color).toBe("rgb(255, 255, 255)");
  });

  it("uses a dark ink on a light colour", () => {
    expect(badge({ look: { ...look, colour: "#f6f2ea" } }).style.color).toBe(
      "rgb(27, 24, 20)",
    );
  });

  it("draws the icon in place of the label", () => {
    const element = badge({ look: { ...look, icon } });
    expect(element.textContent?.trim()).toBe("");
    expect(element.querySelector("svg path")).not.toBeNull();
  });

  it("names an icon-only badge by its label", () => {
    const { getByRole } = render(Badge, { look: { ...look, icon } });
    expect(getByRole("img", { name: "BUR" })).toBeTruthy();
  });

  it("adds its text after the label", () => {
    const element = badge({ look, text: "3" });
    expect(element.textContent?.replace(/\s+/g, " ").trim()).toBe("BUR 3");
  });
});
