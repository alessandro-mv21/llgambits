// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ACCENTS,
  contrastRatio,
  palette,
  TOKEN_COLOURS,
  type AccentName,
} from "./palette";
import { applyAccent, applyTheme, loadAccent, saveAccent } from "./theme";
import tokensCss from "./styles/tokens.css?raw";

const NAMES = Object.keys(ACCENTS) as AccentName[];
const MODES = ["light", "dark"] as const;

function fakeStorage(initial: Record<string, string> = {}): Storage {
  const data = new Map(Object.entries(initial));
  return {
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => void data.set(k, v),
  } as unknown as Storage;
}

describe("accent palettes", () => {
  it("offers the six presets, vermilion first", () => {
    expect(NAMES).toEqual([
      "vermilion",
      "ochre",
      "teal",
      "cobalt",
      "plum",
      "graphite",
    ]);
    expect(ACCENTS.vermilion.label).toBe("Vermilion (default)");
  });

  for (const name of NAMES) {
    for (const mode of MODES) {
      const base = palette[mode];
      const { accent, accentInk } = ACCENTS[name][mode];
      it.each([
        ["paper", base.paper],
        ["surface", base.surface],
        ["sunken", base.sunken],
      ])(`${name} ${mode}: accent on %s meets AA`, (_, background) => {
        expect(contrastRatio(accent, background)).toBeGreaterThanOrEqual(4.5);
      });
      it(`${name} ${mode}: accentInk on accent meets AA`, () => {
        expect(contrastRatio(accentInk, accent)).toBeGreaterThanOrEqual(4.5);
      });
    }
  }
});

describe("tokens.css", () => {
  it("has one block per accent and theme, mirroring ACCENTS", () => {
    for (const name of NAMES) {
      for (const mode of MODES) {
        const block = tokensCss.match(
          new RegExp(
            `:root\\[data-theme="${mode}"\\]\\[data-accent="${name}"\\]\\s*\\{([^}]*)\\}`,
          ),
        );
        expect(block, `${name} ${mode} block in tokens.css`).not.toBeNull();
        const { accent, accentInk } = ACCENTS[name][mode];
        expect(block?.[1]).toContain(`--accent: ${accent};`);
        expect(block?.[1]).toContain(`--accent-ink: ${accentInk};`);
      }
    }
  });

  it("does not resolve the theme with a media query", () => {
    // "Auto" is resolved to a concrete data-theme by applyTheme, so the
    // accent selectors above also cover it.
    expect(tokensCss).not.toContain("prefers-color-scheme");
  });
});

describe("loadAccent and saveAccent", () => {
  it("defaults to vermilion", () => {
    expect(loadAccent(fakeStorage())).toBe("vermilion");
    expect(loadAccent(null)).toBe("vermilion");
  });

  it("remembers the choice under studio.accent", () => {
    const storage = fakeStorage();
    saveAccent(storage, "teal");
    expect(storage.getItem("studio.accent")).toBe("teal");
    expect(loadAccent(storage)).toBe("teal");
  });

  it("ignores a stored value that is not an accent", () => {
    expect(loadAccent(fakeStorage({ "studio.accent": "magenta" }))).toBe(
      "vermilion",
    );
    // Names of Object.prototype must not count as accents.
    expect(loadAccent(fakeStorage({ "studio.accent": "constructor" }))).toBe(
      "vermilion",
    );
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
    expect(loadAccent(broken)).toBe("vermilion");
    expect(() => saveAccent(broken, "plum")).not.toThrow();
    expect(() => saveAccent(null, "plum")).not.toThrow();
  });
});

describe("applyAccent", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    delete document.documentElement.dataset.theme;
    delete document.documentElement.dataset.accent;
  });

  it("sets data-accent on the root element", () => {
    applyAccent("cobalt");
    expect(document.documentElement.dataset.accent).toBe("cobalt");
  });

  it.each([
    ["system", true, "dark"],
    ["system", false, "light"],
    ["light", true, "light"],
    ["dark", false, "dark"],
  ] as const)(
    "pairs with a concrete theme (%s, system dark: %s)",
    (choice, prefersDark, expected) => {
      vi.stubGlobal("matchMedia", () => ({ matches: prefersDark }));
      applyTheme(choice);
      applyAccent("plum");
      const root = document.documentElement;
      // The pair the stylesheet selects on: one of the tokens.css blocks.
      expect(root.dataset.theme).toBe(expected);
      expect(tokensCss).toContain(
        `:root[data-theme="${root.dataset.theme}"][data-accent="${root.dataset.accent}"]`,
      );
    },
  );
});

describe("the board", () => {
  // The defaults of `default_team_colours()` in `src/studio/project.py`.
  const TEAM_COLOURS = ["#2f7fd0", "#d4552f"];
  const MODES_BOARDS = MODES.map((mode) => palette[mode].board);

  it("is not the paper", () => {
    for (const mode of MODES) {
      expect(palette[mode].board).not.toBe(palette[mode].paper);
    }
  });

  // WCAG 1.4.11: a graphic that must be seen reaches 3:1.
  it.each([...TOKEN_COLOURS, ...TEAM_COLOURS])(
    "shows %s at 3:1 in both themes",
    (colour) => {
      for (const board of MODES_BOARDS) {
        expect(contrastRatio(colour, board)).toBeGreaterThanOrEqual(3);
      }
    },
  );

  it("has eight token colours, all different", () => {
    expect(new Set(TOKEN_COLOURS).size).toBe(8);
  });
});
