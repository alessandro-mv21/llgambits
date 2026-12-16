import {
  clampLayout,
  DEFAULT_LAYOUT,
  loadLayout,
  MIN_BOTTOM,
  MIN_SIDE,
  maxSize,
  saveLayout,
  type Layout,
} from "../layout";
import { browserStorage } from "../theme";

export type Panel = "left" | "right" | "bottom";

/**
 * The panel layout of one project's workspace.
 *
 * `wanted` is what the user set, remembered in `localStorage` under the scope
 * (the project's path). `shown` is `wanted` limited to the size of the
 * window, so a narrow window never loses the wanted sizes: they come back
 * when it grows.
 */
export class LayoutState {
  wanted: Layout = $state({ ...DEFAULT_LAYOUT });
  width = $state(typeof window === "undefined" ? 1600 : window.innerWidth);
  height = $state(typeof window === "undefined" ? 900 : window.innerHeight);

  readonly #storage: Storage | null;
  readonly #scope: string;

  /**
   * Args:
   *   scope: What the layout belongs to, such as the path of the project.
   *   storage: Where it is remembered; the browser's `localStorage` when
   *     omitted.
   */
  constructor(scope: string, storage: Storage | null = browserStorage()) {
    this.#storage = storage;
    this.#scope = scope;
    this.wanted = loadLayout(storage, scope);
  }

  /** The layout to draw: `wanted`, limited to the window. */
  shown: Layout = $derived(clampLayout(this.wanted, this.width, this.height));

  /** Tells the layout how big the workspace is. */
  resize(width: number, height: number): void {
    this.width = width;
    this.height = height;
  }

  /** Smallest size of a panel. */
  min(panel: Panel): number {
    return panel === "bottom" ? MIN_BOTTOM : MIN_SIDE;
  }

  /** Largest size a panel can have now. */
  max(panel: Panel): number {
    return maxSize(this.shown, panel, this.width, this.height);
  }

  /** Gives a panel a size, within its limits, and opens it. */
  setSize(panel: Panel, size: number): void {
    this.#update({
      [panel]: Math.min(this.max(panel), Math.max(this.min(panel), size)),
      [`${panel}Open`]: true,
    });
  }

  /** Collapses a panel, or opens it again at its remembered size. */
  toggle(panel: Panel): void {
    this.#update({ [`${panel}Open`]: !this.wanted[`${panel}Open`] });
  }

  /** Opens a panel; does nothing if it is open. */
  open(panel: Panel): void {
    if (!this.wanted[`${panel}Open`]) this.toggle(panel);
  }

  #update(change: Partial<Layout>): void {
    this.wanted = { ...this.wanted, ...change };
    saveLayout(this.#storage, this.wanted, this.#scope);
  }
}
