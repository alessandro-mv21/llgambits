/**
 * The colours of the Notebook design system, light and dark.
 *
 * This module is the source of truth for the colour values: `styles/tokens.css`
 * repeats them as CSS custom properties (`inkMuted` becomes `--ink-muted`) and
 * `theme.test.ts` and `accent.test.ts` fail if the two drift apart or if a
 * text pair falls under WCAG AA (4.5:1).
 */

export interface Palette {
  /** Page background: warm paper. */
  paper: string;
  /** Raised areas on the paper: panels, fields, buttons. */
  surface: string;
  /** Recessed areas: code, table stripes, key caps. */
  sunken: string;
  /**
   * The surface of the board. Token fills, team rings and zone overlays are
   * drawn on it and reach 3:1 against it (`accent.test.ts`).
   */
  board: string;
  /** Main text. */
  ink: string;
  /** Secondary text and small labels. */
  inkMuted: string;
  /** Hairlines between areas. */
  rule: string;
  /** Outlines of controls. */
  border: string;
  /** The one accent: primary actions, the active item, focus. */
  accent: string;
  /** Text and icons on an `accent` background. */
  accentInk: string;
  /** Informational colour (also the "ally" colour). */
  info: string;
  /** Errors and destructive actions (also the "enemy" colour). */
  danger: string;
  /** Success. */
  positive: string;
}

/** The two colours that change with the accent. */
export interface AccentColours {
  /** The accent itself. */
  accent: string;
  /** Text and icons on an `accent` background. */
  accentInk: string;
}

export type AccentName =
  "vermilion" | "ochre" | "teal" | "cobalt" | "plum" | "graphite";

/**
 * The accent presets the user can pick, in menu order. Each one is a pair for
 * light and dark that keeps `accent` on `paper`, `surface` and `sunken`, and
 * `accentInk` on `accent`, at WCAG AA (4.5:1); `accent.test.ts` checks it.
 * Vermilion is the default.
 */
export const ACCENTS: Record<
  AccentName,
  { label: string; light: AccentColours; dark: AccentColours }
> = {
  vermilion: {
    label: "Vermilion (default)",
    light: { accent: "#b53b0b", accentInk: "#ffffff" },
    dark: { accent: "#ec7a45", accentInk: "#1b1814" },
  },
  ochre: {
    label: "Ochre",
    light: { accent: "#8a5a00", accentInk: "#ffffff" },
    dark: { accent: "#e0a83a", accentInk: "#1b1814" },
  },
  teal: {
    label: "Teal",
    light: { accent: "#0f6b6b", accentInk: "#ffffff" },
    dark: { accent: "#4fb3a9", accentInk: "#1b1814" },
  },
  cobalt: {
    label: "Cobalt",
    light: { accent: "#1d4ed8", accentInk: "#ffffff" },
    dark: { accent: "#7ea6f6", accentInk: "#1b1814" },
  },
  plum: {
    label: "Plum",
    light: { accent: "#8a2c6b", accentInk: "#ffffff" },
    dark: { accent: "#d688bf", accentInk: "#1b1814" },
  },
  graphite: {
    label: "Graphite",
    light: { accent: "#3d3833", accentInk: "#ffffff" },
    dark: { accent: "#d9cfc0", accentInk: "#1b1814" },
  },
};

/** The base palette; its accent is the default one (vermilion). */
export const palette: Record<"light" | "dark", Palette> = {
  light: {
    paper: "#f6f2ea",
    surface: "#fbf8f2",
    sunken: "#ece5d8",
    board: "#e8dfca",
    ink: "#24211d",
    inkMuted: "#6b6150",
    rule: "#ddd5c7",
    border: "#cfc5b4",
    ...ACCENTS.vermilion.light,
    info: "#2f5d8a",
    danger: "#a33a2f",
    positive: "#2f6a4a",
  },
  dark: {
    paper: "#1b1814",
    surface: "#24201b",
    sunken: "#14110e",
    board: "#0f0d0a",
    ink: "#ece6da",
    inkMuted: "#a89f8f",
    rule: "#343029",
    border: "#4a4338",
    ...ACCENTS.vermilion.dark,
    info: "#7fa8d6",
    danger: "#e0877c",
    positive: "#7fbf9a",
  },
};

/**
 * The fills of tokens, badges and zones that have no colour of their own, in
 * the order of the hash that picks them. Each one reaches 3:1 against the
 * `board` of both themes (`accent.test.ts` checks it), and 4.5:1 against
 * `LIGHT_INK`, the text written on it (`look.test.ts` checks it).
 */
export const TOKEN_COLOURS: readonly string[] = [
  "#b8321c",
  "#2a6fb8",
  "#3d7a1f",
  "#8a5ab0",
  "#a2630f",
  "#b03a74",
  "#1c7f8f",
  "#5f6b8f",
];

/** Text on a dark fill. */
export const LIGHT_INK = "#ffffff";

/** Text on a light fill. */
export const DARK_INK = "#1b1814";

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

/**
 * The WCAG contrast ratio between two `#rrggbb` colours, from 1 to 21.
 */
export function contrastRatio(a: string, b: string): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}
