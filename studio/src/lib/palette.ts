/**
 * The colours of the Notebook design system, light and dark.
 *
 * This module is the source of truth for the colour values: `styles/tokens.css`
 * repeats them as CSS custom properties (`inkMuted` becomes `--ink-muted`) and
 * `theme.test.ts` fails if the two drift apart or if a text pair falls under
 * WCAG AA (4.5:1).
 */

export interface Palette {
  /** Page background: warm paper. */
  paper: string;
  /** Raised areas on the paper: panels, fields, buttons. */
  surface: string;
  /** Recessed areas: code, table stripes, key caps. */
  sunken: string;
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

export const palette: Record<"light" | "dark", Palette> = {
  light: {
    paper: "#f6f2ea",
    surface: "#fbf8f2",
    sunken: "#ece5d8",
    ink: "#24211d",
    inkMuted: "#6b6150",
    rule: "#ddd5c7",
    border: "#cfc5b4",
    accent: "#c2410c",
    accentInk: "#ffffff",
    info: "#2f5d8a",
    danger: "#a33a2f",
    positive: "#2f6a4a",
  },
  dark: {
    paper: "#1b1814",
    surface: "#24201b",
    sunken: "#14110e",
    ink: "#ece6da",
    inkMuted: "#a89f8f",
    rule: "#343029",
    border: "#4a4338",
    accent: "#ec7a45",
    accentInk: "#1b1814",
    info: "#7fa8d6",
    danger: "#e0877c",
    positive: "#7fbf9a",
  },
};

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
