import { mount } from "svelte";
import "./lib/styles/tokens.css";
import "./lib/styles/base.css";
import App from "./App.svelte";
import {
  applyAccent,
  applyTheme,
  browserStorage,
  loadAccent,
  loadThemeChoice,
} from "./lib/theme";

// Set the theme and accent before the first paint so a dark system does not
// flash light.
applyTheme(loadThemeChoice(browserStorage()));
applyAccent(loadAccent(browserStorage()));

mount(App, { target: document.getElementById("app")! });
