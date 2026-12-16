import { mount } from "svelte";
import "./lib/styles/tokens.css";
import "./lib/styles/base.css";
import App from "./App.svelte";
import { applyTheme, browserStorage, loadThemeChoice } from "./lib/theme";

// Set the theme before the first paint so a dark system does not flash light.
applyTheme(loadThemeChoice(browserStorage()));

mount(App, { target: document.getElementById("app")! });
