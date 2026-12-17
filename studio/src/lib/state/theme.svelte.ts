import type { AccentName } from "../palette";
import {
  applyAccent,
  browserStorage,
  loadAccent,
  loadThemeChoice,
  saveAccent,
  saveThemeChoice,
  type ThemeChoice,
} from "../theme";

const ORDER: ThemeChoice[] = ["system", "light", "dark"];

/** The theme the user chose, remembered in `localStorage`. */
class ThemeState {
  choice: ThemeChoice = $state(loadThemeChoice(browserStorage()));

  /** Chooses a theme and remembers it. */
  set(choice: ThemeChoice): void {
    this.choice = choice;
    saveThemeChoice(browserStorage(), choice);
  }

  /** Moves to the next choice: system, light, dark, system... */
  cycle(): void {
    this.set(ORDER[(ORDER.indexOf(this.choice) + 1) % ORDER.length]);
  }
}

export const theme = new ThemeState();

/** The accent colour the user chose, remembered in `localStorage`. */
class AccentState {
  name: AccentName = $state(loadAccent(browserStorage()));

  /** Chooses an accent, shows it and remembers it. */
  set(name: AccentName): void {
    this.name = name;
    applyAccent(name);
    saveAccent(browserStorage(), name);
  }
}

export const accent = new AccentState();
