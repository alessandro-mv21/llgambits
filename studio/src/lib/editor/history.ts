import { formatPath } from "../forms/paths";

/** Most steps the history keeps; the oldest are forgotten. */
const MAX_STEPS = 200;

/** Pushes of the same group closer than this (in ms) are one step, unless the push says otherwise. */
const MERGE_WINDOW = 1000;

/**
 * The undo history of an editor: the values the document has had.
 *
 * A step is the value before a change. Typing in one field is many changes
 * but one step: a push with the same `group` as the one before, less than a
 * second after it, replaces the value instead of adding to the history. Only
 * a push merges, never an undo or a redo: what follows one starts a step of
 * its own.
 */
export class History<T> {
  readonly #values: T[];
  #index = 0;
  #lastGroup: string | undefined;
  #lastPush = 0;

  /** Args: initial: The value the document starts with; undo goes back to it. */
  constructor(initial: T) {
    this.#values = [initial];
  }

  /** Whether there is a step to go back to. */
  get canUndo(): boolean {
    return this.#index > 0;
  }

  /** Whether an undone step can be done again. */
  get canRedo(): boolean {
    return this.#index < this.#values.length - 1;
  }

  /**
   * Records the document's new value. What was undone and not redone is lost.
   *
   * Args:
   *   value: The new value.
   *   group: What the change is part of, such as the path of the field being
   *     typed in; none for a change that is a step of its own.
   *   window: How long (ms) after the previous push the group still merges
   *     with it; `Infinity` for a group that stays open until a push of
   *     another group or of none.
   */
  push(value: T, group?: string, window = MERGE_WINDOW): void {
    const now = Date.now();
    const merges =
      group !== undefined &&
      group === this.#lastGroup &&
      now - this.#lastPush < window &&
      this.#index > 0 &&
      this.#index === this.#values.length - 1;
    this.#lastGroup = group;
    this.#lastPush = now;
    if (merges) {
      this.#values[this.#index] = value;
      return;
    }
    this.#values.length = this.#index + 1;
    this.#values.push(value);
    this.#index += 1;
    if (this.#values.length > MAX_STEPS + 1) {
      this.#values.shift();
      this.#index -= 1;
    }
  }

  /** Goes back one step; returns the value then, or null if there is none. */
  undo(): T | null {
    if (!this.canUndo) return null;
    this.#lastGroup = undefined;
    this.#index -= 1;
    return this.#values[this.#index];
  }

  /** Does an undone step again; returns the value, or null if there is none. */
  redo(): T | null {
    if (!this.canRedo) return null;
    this.#lastGroup = undefined;
    this.#index += 1;
    return this.#values[this.#index];
  }
}

type Container = Record<string | number, unknown>;

const isContainer = (value: unknown): value is Container =>
  typeof value === "object" && value !== null;

/**
 * Finds the field a change is about, to group the typing in it.
 *
 * Args:
 *   before: The document before the change.
 *   after: The document after it. Parts that did not change are the same
 *     objects in both, as `paths.set` leaves them.
 *
 * Returns:
 *   The path of the field (`effects[1].power`) when the change replaces one
 *   text, number, boolean or null with another; undefined for any other
 *   change (a key or an item added or taken away, several fields at once).
 */
export function fieldOfChange(
  before: unknown,
  after: unknown,
): string | undefined {
  const path: (string | number)[] = [];
  let a = before;
  let b = after;
  for (;;) {
    const [left, right] = [a, b];
    if (
      !isContainer(left) ||
      !isContainer(right) ||
      Array.isArray(left) !== Array.isArray(right)
    ) {
      break;
    }
    const keys = new Set([...Object.keys(left), ...Object.keys(right)]);
    const changed = [...keys].filter(
      (key) => !Object.is(left[key], right[key]),
    );
    if (changed.length !== 1) return undefined;
    const key = Array.isArray(left) ? Number(changed[0]) : changed[0];
    path.push(key);
    a = left[key];
    b = right[key];
  }
  const scalar = (value: unknown) => value !== undefined && !isContainer(value);
  return path.length > 0 && scalar(a) && scalar(b)
    ? formatPath(path)
    : undefined;
}

/**
 * Tells whether a key press asks to undo or redo: Ctrl+Z or Cmd+Z undoes;
 * Ctrl+Shift+Z, Cmd+Shift+Z and Ctrl+Y redo.
 */
export function historyShortcut(event: KeyboardEvent): "undo" | "redo" | null {
  if ((!event.ctrlKey && !event.metaKey) || event.altKey) return null;
  const key = event.key.toLowerCase();
  if (key === "z") return event.shiftKey ? "redo" : "undo";
  if (key === "y" && !event.shiftKey) return "redo";
  return null;
}
