/**
 * Sizes and open state of the workspace panels, and how they are kept to what
 * the window can show.
 */

/**
 * Sizes in pixels and open flags of the three resizable panels.
 *
 * Attributes:
 *   left: Width of the left panel.
 *   right: Width of the right panel.
 *   bottom: Height of the bottom panel.
 *   leftOpen: False when the left panel is collapsed.
 *   rightOpen: False when the right panel is collapsed.
 *   bottomOpen: False when the bottom panel is collapsed.
 */
export interface Layout {
  left: number;
  right: number;
  bottom: number;
  leftOpen: boolean;
  rightOpen: boolean;
  bottomOpen: boolean;
}

export const DEFAULT_LAYOUT: Layout = {
  left: 260,
  right: 320,
  bottom: 320,
  leftOpen: true,
  rightOpen: true,
  bottomOpen: true,
};

/** Smallest width of a side panel. */
export const MIN_SIDE = 180;
/** Largest width of a side panel, as a share of the window width. */
export const MAX_SIDE_SHARE = 0.4;
/** Smallest height of the bottom panel. */
export const MIN_BOTTOM = 120;
/** Largest height of the bottom panel, as a share of the window height. */
export const MAX_BOTTOM_SHARE = 0.5;
/** Width the centre keeps for the tabs. */
export const MIN_CENTRE = 360;
/** Thickness of a divider between two areas. */
export const DIVIDER = 6;

function between(value: number, min: number, max: number): number {
  return Math.round(Math.max(min, Math.min(value, max)));
}

/**
 * The layout the window can show.
 *
 * Side panels stay between 180 px and 40% of the width, the bottom panel
 * between 120 px and 50% of the height. The centre keeps at least 360 px
 * (after the two dividers): when the open side panels leave less, the right
 * one shrinks first, down to its minimum, then the left one. A collapsed
 * panel takes no room, but keeps its size for when it opens again.
 *
 * Args:
 *   layout: The wanted layout, as stored.
 *   width: Width of the workspace in pixels.
 *   height: Height of the workspace in pixels.
 *
 * Returns:
 *   A new layout with the sizes limited; the open flags are unchanged. When
 *   the window is too small for every minimum, the minimums win.
 */
export function clampLayout(
  layout: Layout,
  width: number,
  height: number,
): Layout {
  const maxSide = Math.max(MIN_SIDE, width * MAX_SIDE_SHARE);
  let left = between(layout.left, MIN_SIDE, maxSide);
  let right = between(layout.right, MIN_SIDE, maxSide);
  const bottom = between(
    layout.bottom,
    MIN_BOTTOM,
    Math.max(MIN_BOTTOM, height * MAX_BOTTOM_SHARE),
  );

  const room = width - MIN_CENTRE - 2 * DIVIDER;
  let excess =
    (layout.leftOpen ? left : 0) + (layout.rightOpen ? right : 0) - room;
  if (excess > 0 && layout.rightOpen) {
    const cut = Math.min(excess, right - MIN_SIDE);
    right -= cut;
    excess -= cut;
  }
  if (excess > 0 && layout.leftOpen) {
    left -= Math.min(excess, left - MIN_SIDE);
  }
  return {
    ...layout,
    left: Math.round(left),
    right: Math.round(right),
    bottom,
  };
}

/**
 * The largest size a panel can be given now: its own limit, and what the
 * centre leaves. Used for the `aria-valuemax` of a divider.
 *
 * Args:
 *   layout: The layout in force.
 *   panel: The panel to measure.
 *   width: Width of the workspace in pixels.
 *   height: Height of the workspace in pixels.
 */
export function maxSize(
  layout: Layout,
  panel: "left" | "right" | "bottom",
  width: number,
  height: number,
): number {
  const probe = { ...layout, [panel]: Infinity, [`${panel}Open`]: true };
  if (panel === "bottom") {
    return clampLayout(probe, width, height).bottom;
  }
  // The other side panel keeps its size; only this one grows.
  const other = panel === "left" ? "right" : "left";
  const otherSize = layout[`${other}Open`] ? layout[other] : 0;
  const room = width - MIN_CENTRE - 2 * DIVIDER - otherSize;
  return Math.max(MIN_SIDE, Math.floor(Math.min(width * MAX_SIDE_SHARE, room)));
}

const STORAGE_KEY = "studio.layout";

function storageKey(scope: string): string {
  return scope === "" ? STORAGE_KEY : `${STORAGE_KEY}:${scope}`;
}

function isLayout(value: unknown): value is Layout {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  const sizes = [v.left, v.right, v.bottom];
  const flags = [v.leftOpen, v.rightOpen, v.bottomOpen];
  return (
    sizes.every((n) => typeof n === "number" && Number.isFinite(n) && n > 0) &&
    flags.every((f) => typeof f === "boolean")
  );
}

/**
 * The remembered layout.
 *
 * Args:
 *   storage: Where it is kept; null when the browser denies one.
 *   scope: Keeps a separate layout, such as per project; empty for the shared
 *     one.
 *
 * Returns:
 *   The stored layout, or `DEFAULT_LAYOUT` when nothing valid is stored or
 *   the storage is missing or fails.
 */
export function loadLayout(storage: Storage | null, scope = ""): Layout {
  try {
    const raw = storage?.getItem(storageKey(scope)) ?? null;
    if (raw === null) return { ...DEFAULT_LAYOUT };
    const value: unknown = JSON.parse(raw);
    if (!isLayout(value)) return { ...DEFAULT_LAYOUT };
    const { left, right, bottom, leftOpen, rightOpen, bottomOpen } = value;
    return { left, right, bottom, leftOpen, rightOpen, bottomOpen };
  } catch {
    return { ...DEFAULT_LAYOUT };
  }
}

/**
 * Remembers the layout; does nothing when the storage is missing or fails.
 *
 * Args:
 *   storage: Where to keep it.
 *   layout: The layout to remember.
 *   scope: As for `loadLayout`.
 */
export function saveLayout(
  storage: Storage | null,
  layout: Layout,
  scope = "",
): void {
  try {
    storage?.setItem(storageKey(scope), JSON.stringify(layout));
  } catch {
    // The layout only lasts until the page is closed.
  }
}
