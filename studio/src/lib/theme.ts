import { ACCENTS, type AccentName } from "./palette";

export type ThemeChoice = "system" | "light" | "dark";

const STORAGE_KEY = "studio.theme";
const CHOICES: readonly string[] = ["system", "light", "dark"];

/**
 * The theme to show: the choice itself, or the system preference for "system".
 */
export function resolveTheme(
  choice: ThemeChoice,
  prefersDark: boolean,
): "light" | "dark" {
  if (choice === "system") return prefersDark ? "dark" : "light";
  return choice;
}

/**
 * The browser's `localStorage`, or null when the browser denies access to it
 * (touching the property can throw, for instance with cookies blocked).
 */
export function browserStorage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

/**
 * The remembered choice; "system" when nothing valid is stored or the storage
 * is missing or fails.
 */
export function loadThemeChoice(storage: Storage | null): ThemeChoice {
  try {
    const stored = storage?.getItem(STORAGE_KEY) ?? null;
    return stored !== null && CHOICES.includes(stored)
      ? (stored as ThemeChoice)
      : "system";
  } catch {
    return "system";
  }
}

/**
 * Remembers the choice; does nothing when the storage is missing or fails.
 */
export function saveThemeChoice(
  storage: Storage | null,
  choice: ThemeChoice,
): void {
  try {
    storage?.setItem(STORAGE_KEY, choice);
  } catch {
    // The choice only lasts until the page is closed.
  }
}

const DARK_QUERY = "(prefers-color-scheme: dark)";

/**
 * Sets `data-theme` on the root element for the choice. `main.ts` calls this
 * before the app is mounted, so the first paint already has the right colours.
 */
export function applyTheme(choice: ThemeChoice): void {
  document.documentElement.dataset.theme = resolveTheme(
    choice,
    window.matchMedia(DARK_QUERY).matches,
  );
}

/**
 * Applies the choice and, when it is "system", follows later changes of the
 * system preference. Returns a function that stops following.
 */
export function watchTheme(choice: ThemeChoice): () => void {
  applyTheme(choice);
  if (choice !== "system") return () => {};
  const query = window.matchMedia(DARK_QUERY);
  const onChange = () => applyTheme(choice);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

const ACCENT_KEY = "studio.accent";
const DEFAULT_ACCENT: AccentName = "vermilion";

function isAccentName(value: string): value is AccentName {
  return Object.hasOwn(ACCENTS, value);
}

/**
 * The remembered accent; vermilion when nothing valid is stored or the
 * storage is missing or fails.
 */
export function loadAccent(storage: Storage | null): AccentName {
  try {
    const stored = storage?.getItem(ACCENT_KEY) ?? null;
    return stored !== null && isAccentName(stored) ? stored : DEFAULT_ACCENT;
  } catch {
    return DEFAULT_ACCENT;
  }
}

/**
 * Remembers the accent; does nothing when the storage is missing or fails.
 */
export function saveAccent(storage: Storage | null, name: AccentName): void {
  try {
    storage?.setItem(ACCENT_KEY, name);
  } catch {
    // The choice only lasts until the page is closed.
  }
}

/**
 * Sets `data-accent` on the root element. The accent is independent of the
 * theme: `tokens.css` has a block for each pair of accent and `data-theme`
 * (which is always light or dark, also for the "system" choice).
 */
export function applyAccent(name: AccentName): void {
  document.documentElement.dataset.accent = name;
}
