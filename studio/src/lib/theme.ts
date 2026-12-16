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
 * The remembered choice; "system" when nothing valid is stored.
 */
export function loadThemeChoice(storage: Storage): ThemeChoice {
  const stored = storage.getItem(STORAGE_KEY);
  return stored !== null && CHOICES.includes(stored)
    ? (stored as ThemeChoice)
    : "system";
}

export function saveThemeChoice(storage: Storage, choice: ThemeChoice): void {
  storage.setItem(STORAGE_KEY, choice);
}

/**
 * Applies the choice to the document: sets `data-theme` on the root element
 * and, when the choice is "system", follows later changes of the system
 * preference. Returns a function that stops following.
 */
export function applyTheme(choice: ThemeChoice): () => void {
  const query = window.matchMedia("(prefers-color-scheme: dark)");
  const apply = () => {
    document.documentElement.dataset.theme = resolveTheme(
      choice,
      query.matches,
    );
  };
  apply();
  if (choice !== "system") return () => {};
  query.addEventListener("change", apply);
  return () => query.removeEventListener("change", apply);
}
