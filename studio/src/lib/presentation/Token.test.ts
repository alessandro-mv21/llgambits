// @vitest-environment jsdom
import { render, screen } from "@testing-library/svelte";
import { describe, expect, it } from "vitest";
import icons from "./icons.json";
import Token from "./Token.svelte";
import type { ResolvedBadge, TokenModel } from "./look";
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

  describe("in a battle", () => {
    const burn: ResolvedBadge = { colour: "#d4552f", label: "BUR", icon: null };

    it("draws nothing more than before when the battle's props are absent", () => {
      const { container } = render(Token, base);
      for (const name of [
        "hp",
        "hp-fill",
        "active",
        "charge",
        "pip",
        "resource-bar",
      ]) {
        expect(part(container, name)).toBeNull();
      }
      expect(container.querySelector("[data-part='badges']")).toBeNull();
      expect(screen.getByRole("img").style.filter).toBe("");
    });

    it("draws the hit points as a bar as wide as the share that is left", () => {
      const { container } = render(Token, {
        ...base,
        hp: { value: 15, max: 40 },
      });
      const track = Number(part(container, "hp")?.getAttribute("width"));
      const fill = Number(part(container, "hp-fill")?.getAttribute("width"));
      expect(track).toBeGreaterThan(0);
      expect(fill / track).toBeCloseTo(15 / 40);
    });

    it("keeps the bar inside its track whatever the hit points are", () => {
      const width = (value: number, max: number) => {
        const { container, unmount } = render(Token, {
          ...base,
          hp: { value, max },
        });
        const w = Number(part(container, "hp-fill")?.getAttribute("width"));
        unmount();
        return w;
      };
      expect(width(0, 40)).toBe(0);
      expect(width(-5, 40)).toBe(0);
      expect(width(50, 40)).toBe(width(40, 40));
    });

    it("draws a resource of six at most as pips, the full ones filled", () => {
      const { container } = render(Token, {
        ...base,
        resources: [{ value: 2, max: 3 }],
      });
      const pips = [...container.querySelectorAll("[data-part='pip']")];
      expect(pips).toHaveLength(3);
      expect(pips.map((pip) => pip.getAttribute("data-full"))).toEqual([
        "true",
        "true",
        "false",
      ]);
      expect(part(container, "resource-bar")).toBeNull();
    });

    it("draws a bigger resource as a thin bar as wide as the share that is left", () => {
      const { container } = render(Token, {
        ...base,
        resources: [{ value: 5, max: 20 }],
      });
      expect(container.querySelectorAll("[data-part='pip']")).toHaveLength(0);
      const track = Number(
        part(container, "resource-bar")?.getAttribute("width"),
      );
      const fill = Number(
        part(container, "resource-bar-fill")?.getAttribute("width"),
      );
      expect(fill / track).toBeCloseTo(5 / 20);
    });

    it("stacks the resources below the hit points and skips one without a maximum", () => {
      const { container } = render(Token, {
        ...base,
        hp: { value: 15, max: 40 },
        resources: [
          { value: 1, max: 2 },
          { value: 0, max: 0 },
          { value: 9, max: 12 },
        ],
      });
      expect(container.querySelectorAll("[data-part='pip']")).toHaveLength(2);
      const bar = part(container, "resource-bar");
      const [pipY, barY, hpY] = [
        Number(part(container, "pip")?.getAttribute("cy")),
        Number(bar?.getAttribute("y")),
        Number(part(container, "hp")?.getAttribute("y")),
      ];
      expect(pipY).toBeGreaterThan(hpY);
      expect(barY).toBeGreaterThan(pipY);
    });

    it("greys a KO unit", () => {
      render(Token, { ...base, ko: true });
      expect(screen.getByRole("img").style.filter).toBe("grayscale(1)");
    });

    it("highlights the acting unit and rings the one that is charging", () => {
      const { container } = render(Token, {
        ...base,
        active: true,
        charging: true,
      });
      expect(part(container, "active")).not.toBeNull();
      expect(part(container, "charge")).not.toBeNull();
    });

    it("shows the status badges with their charges", () => {
      const { container } = render(Token, {
        ...base,
        badges: [
          { look: burn, count: 2, label: "Burn" },
          { look: { ...burn, label: "FOC" }, count: null, label: "Focus" },
        ],
      });
      const badges = container.querySelector("[data-part='badges']");
      expect(badges?.textContent).toContain("BUR");
      expect(badges?.textContent).toContain("2");
      expect(badges?.textContent).toContain("FOC");
      expect(badges?.querySelector("[title='Burn']")).not.toBeNull();
    });

    it("shows only the first badges and counts the rest", () => {
      const badges = Array.from({ length: 5 }, (_, i) => ({
        look: { ...burn, label: `S${i}` },
        count: null,
        label: `Status ${i}`,
      }));
      const { container } = render(Token, { ...base, badges });
      const shown = container.querySelector("[data-part='badges']");
      expect(shown?.textContent).toContain("S2");
      expect(shown?.textContent).not.toContain("S3");
      expect(shown?.textContent).toContain("+2");
    });
  });
});
