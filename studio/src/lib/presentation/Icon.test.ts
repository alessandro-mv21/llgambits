// @vitest-environment jsdom
import { render } from "@testing-library/svelte";
import { describe, expect, it } from "vitest";
import Icon from "./Icon.svelte";
import icons from "./icons.json";

const name = Object.keys(icons)[0];
const path = (icons as Record<string, { path: string }>)[name].path;

describe("Icon", () => {
  it("draws the path of the icon in a 512 box at the size asked", () => {
    const { container } = render(Icon, { name, size: 24 });
    const svg = container.querySelector("svg");
    expect(svg?.getAttribute("viewBox")).toBe("0 0 512 512");
    expect(svg?.getAttribute("width")).toBe("24");
    expect(svg?.getAttribute("height")).toBe("24");
    const drawn = container.querySelector("path");
    expect(drawn?.getAttribute("d")).toBe(path);
    expect(drawn?.getAttribute("fill")).toBe("currentColor");
  });

  it("is hidden from assistive technology without a label", () => {
    const { container } = render(Icon, { name, size: 16 });
    const svg = container.querySelector("svg");
    expect(svg?.getAttribute("aria-hidden")).toBe("true");
    expect(svg?.getAttribute("role")).toBeNull();
  });

  it("is an image with a name when it has a label", () => {
    const { getByRole, container } = render(Icon, {
      name,
      size: 16,
      label: "Fire",
    });
    expect(getByRole("img", { name: "Fire" })).toBeTruthy();
    expect(container.querySelector("svg")?.hasAttribute("aria-hidden")).toBe(
      false,
    );
  });

  it("draws nothing for a name that is not in the set", () => {
    const { container } = render(Icon, {
      name: "no-such-icon",
      size: 16,
      label: "Nothing",
    });
    expect(container.querySelector("svg")).toBeNull();
  });
});
