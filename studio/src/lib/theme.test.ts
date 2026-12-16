import { describe, expect, it } from "vitest";
import { contrastRatio, palette } from "./palette";
import { loadThemeChoice, resolveTheme, saveThemeChoice } from "./theme";
import tokensCss from "./styles/tokens.css?raw";

describe("theme", () => {
  it("follows the system unless a theme is chosen", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
    expect(resolveTheme("light", true)).toBe("light");
  });
  it("remembers the choice and defaults to system", () => {
    const storage = new Map<string, string>();
    const fake = {
      getItem: (k: string) => storage.get(k) ?? null,
      setItem: (k: string, v: string) => void storage.set(k, v),
    } as unknown as Storage;
    expect(loadThemeChoice(fake)).toBe("system");
    saveThemeChoice(fake, "dark");
    expect(loadThemeChoice(fake)).toBe("dark");
  });
  it("survives storage that throws", () => {
    const broken = {
      getItem: () => {
        throw new DOMException("denied", "SecurityError");
      },
      setItem: () => {
        throw new DOMException("full", "QuotaExceededError");
      },
    } as unknown as Storage;
    expect(loadThemeChoice(broken)).toBe("system");
    expect(() => saveThemeChoice(broken, "dark")).not.toThrow();
    expect(loadThemeChoice(null)).toBe("system");
    expect(() => saveThemeChoice(null, "dark")).not.toThrow();
  });
  it("ignores a stored value that is not a theme", () => {
    const fake = { getItem: () => "sepia" } as unknown as Storage;
    expect(loadThemeChoice(fake)).toBe("system");
  });
});

describe("palette", () => {
  it("computes the WCAG contrast ratio", () => {
    expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 5);
    expect(contrastRatio("#777777", "#777777")).toBeCloseTo(1, 5);
  });

  for (const mode of ["light", "dark"] as const) {
    const colors = palette[mode];
    // WCAG AA for normal-size text is 4.5:1.
    it.each([
      ["ink", "paper"],
      ["ink", "surface"],
      ["inkMuted", "paper"],
      ["inkMuted", "surface"],
      ["inkMuted", "sunken"],
      ["ink", "sunken"],
      ["accent", "paper"],
      ["accent", "surface"],
      ["accent", "sunken"],
      ["info", "paper"],
      ["info", "surface"],
      ["info", "sunken"],
      ["danger", "paper"],
      ["danger", "surface"],
      ["danger", "sunken"],
      ["positive", "paper"],
      ["positive", "surface"],
      ["positive", "sunken"],
      ["accentInk", "accent"],
    ] as const)(`${mode}: %s on %s meets AA`, (fg, bg) => {
      expect(contrastRatio(colors[fg], colors[bg])).toBeGreaterThanOrEqual(4.5);
    });
  }

  it("is mirrored by tokens.css", () => {
    for (const mode of ["light", "dark"] as const) {
      const block = tokensCss.match(
        new RegExp(`:root\\[data-theme="${mode}"\\]\\s*\\{([^}]*)\\}`),
      );
      expect(block, `${mode} block in tokens.css`).not.toBeNull();
      for (const [name, value] of Object.entries(palette[mode])) {
        const variable = `--${name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}`;
        expect(block?.[1]).toContain(`${variable}: ${value};`);
      }
    }
  });
});
