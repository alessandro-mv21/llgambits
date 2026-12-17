const INPUTS = "input, select, textarea";
const FOCUSABLE = "input, select, textarea, button, [tabindex]";

/** Path of the field that holds a field: `effect.power` is in `effect`. */
function parentOf(path: string): string {
  return path.replace(/(\[\d+\]|\.?[^.[\]]+)$/, "");
}

/**
 * Focuses the first input inside an element, or else the first button, or the
 * element itself. A field's own buttons (clear, move) come before its input.
 */
function focus(element: HTMLElement): void {
  const target =
    element.querySelector<HTMLElement>(INPUTS) ??
    element.querySelector<HTMLElement>(FOCUSABLE) ??
    element;
  if (!target.matches(FOCUSABLE)) target.tabIndex = -1;
  target.focus();
  target.scrollIntoView?.({ block: "nearest" });
}

/**
 * Puts the keyboard focus on a field of a form.
 *
 * A field is found by the `data-path` its wrapper carries. A path that has no
 * wrapper (a problem about a condition's row, about something a form shows no
 * field for) falls back to the nearest path above it that has one, then to
 * the form itself.
 *
 * Args:
 *   root: The element the form is in.
 *   path: The field, relative to what the form edits (`effect.power`); empty
 *     for the form as a whole.
 *
 * Returns:
 *   Whether the field itself was found; false when the focus went higher up.
 */
export function focusField(root: HTMLElement, path: string): boolean {
  const wrappers = [...root.querySelectorAll<HTMLElement>("[data-path]")];
  for (let at = path; at !== ""; at = parentOf(at)) {
    const wrapper = wrappers.find((element) => element.dataset.path === at);
    if (wrapper) {
      focus(wrapper);
      return at === path;
    }
  }
  root.tabIndex = -1;
  root.focus();
  return path === "";
}
