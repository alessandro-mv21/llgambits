// @vitest-environment jsdom
import { render, screen } from "@testing-library/svelte";
import { describe, expect, it } from "vitest";
import icons from "./icons.json";
import Token from "./Token.svelte";
import type { TokenModel } from "./look";
import { defaultToken } from "./look";

const model: TokenModel = { id: "knight", name: "Iron Knight" };
const teamColours = { player: "#2f7fd0", opponent: "#d4552f" };
const icon = Object.keys(icons)[0];
const base = {
  look: { ...defaultToken(model, 0), colour: "#b8321c" },
  team: "player" as const,
  teamColours,
  size: 40,
  label: "Iron Knight, player",
};

const part = (container: HTMLElement, name: string) =>
  container.querySelector<SVGElement>(`[data-part="${name}"]`);

describe("Token", () => {
  it("is an image with the label as its name", () => {
    render(Token, base);
    const token = screen.getByRole("img", { name: "Iron Knight, player" });
    expect(token.style.width).toBe("40px");
    expect(token.style.height).toBe("40px");
  });

  it("fills the shape with the colour of the look", () => {
    const { container } = render(Token, base);
    expect(part(container, "body")?.getAttribute("fill")).toBe("#b8321c");
  });

  it("writes the initials in the ink that reads on the fill", () => {
    const inkOf = (text: HTMLElement) =>
      text.closest<HTMLElement>("[data-part='content']")?.style.color;
    const dark = render(Token, base);
    expect(inkOf(dark.getByText("IK"))).toBe("rgb(255, 255, 255)");
    dark.unmount();
    const light = render(Token, {
      ...base,
      look: { ...base.look, colour: "#f6f2ea" },
    });
    expect(inkOf(light.getByText("IK"))).toBe("rgb(27, 24, 20)");
  });

  it("draws the icon instead of the initials", () => {
    const { container } = render(Token, {
      ...base,
      look: { ...base.look, icon },
    });
    expect(screen.queryByText("IK")).toBeNull();
    expect(container.querySelector("[data-part='icon'] svg")).not.toBeNull();
  });

  it("draws the sprite clipped to the shape, over the fill", () => {
    const { container } = render(Token, {
      ...base,
      look: { ...base.look, icon, sprite: "knight 1.png" },
    });
    const image = part(container, "sprite");
    expect(image?.getAttribute("href")).toBe("/api/assets/knight%201.png");
    const clip = image?.getAttribute("clip-path") ?? "";
    const id = clip.match(/url\(#(.+)\)/)?.[1] ?? "";
    expect(id).not.toBe("");
    expect(
      container.querySelector(`clipPath#${CSS.escape(id)}`),
    ).not.toBeNull();
    expect(screen.queryByText("IK")).toBeNull();
    expect(container.querySelector("[data-part='icon']")).toBeNull();
  });

  it("fits the sprite to the bounding box of the shape it is clipped to", () => {
    const box = (
      shape: "circle" | "square" | "diamond" | "hexagon" | "triangle",
    ) => {
      const { container, unmount } = render(Token, {
        ...base,
        look: { ...base.look, shape, sprite: "k.png" },
      });
      const image = part(container, "sprite");
      const read = (name: string) => Number(image?.getAttribute(name));
      const result = {
        x: read("x"),
        y: read("y"),
        w: read("width"),
        h: read("height"),
      };
      unmount();
      return result;
    };
    // A circle of radius 33 around (50, 50): the box is 66 wide and centred.
    const circle = box("circle");
    expect([circle.x, circle.y, circle.w, circle.h]).toEqual([17, 17, 66, 66]);
    // A square is smaller than the circle it is inscribed in.
    const square = box("square");
    expect(square.w).toBeCloseTo(33 * Math.SQRT2, 1);
    expect(square.x).toBeCloseTo(50 - square.w / 2, 1);
    // A triangle is not as high as it is wide.
    const triangle = box("triangle");
    expect(triangle.h).not.toBe(triangle.w);
    expect(triangle.y).toBeCloseTo(17, 1);
  });

  it("rings the token in the colour of its team, solid for the player", () => {
    const { container } = render(Token, base);
    const ring = part(container, "ring");
    expect(ring?.getAttribute("stroke")).toBe("#2f7fd0");
    expect(ring?.getAttribute("fill")).toBe("none");
    expect(ring?.getAttribute("stroke-dasharray")).toBeNull();
  });

  it("dashes the ring of the opponent", () => {
    const { container } = render(Token, { ...base, team: "opponent" });
    const ring = part(container, "ring");
    expect(ring?.getAttribute("stroke")).toBe("#d4552f");
    expect(ring?.getAttribute("stroke-dasharray")).toMatch(/^\d+(\.\d+)? \d+/);
  });

  it("has a notch only when it faces somewhere, towards that side", () => {
    const none = render(Token, base);
    expect(part(none.container, "notch")).toBeNull();
    const tips = new Map<string, string>();
    for (const facing of ["up", "down", "left", "right"] as const) {
      const { container, unmount } = render(Token, { ...base, facing });
      const notch = part(container, "notch");
      expect(notch?.getAttribute("fill")).toBe("#2f7fd0");
      tips.set(facing, notch?.getAttribute("transform") ?? "");
      unmount();
    }
    expect(new Set(tips.values()).size).toBe(4);
    expect(tips.get("up")).toContain("rotate(0)");
    expect(tips.get("right")).toContain("rotate(90)");
  });

  it("puts the notch on the ring of the shape, not on the circle around it", () => {
    const notchOf = (shape: "circle" | "square") =>
      part(
        render(Token, { ...base, facing: "up", look: { ...base.look, shape } })
          .container,
        "notch",
      )?.getAttribute("transform");
    expect(notchOf("square")).not.toBe(notchOf("circle"));
  });

  it("is a different outline for each shape", () => {
    const outlines = (
      ["circle", "square", "diamond", "hexagon", "triangle"] as const
    ).map((shape) => {
      const { container, unmount } = render(Token, {
        ...base,
        look: { ...base.look, shape },
      });
      const d = part(container, "body")?.getAttribute("d");
      unmount();
      return d;
    });
    expect(new Set(outlines).size).toBe(5);
  });
});
