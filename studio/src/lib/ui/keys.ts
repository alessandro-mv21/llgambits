/** Helpers for shortcuts that must leave alone what the user is typing into. */

/** Inputs that are not for typing text; a shortcut is fine on them. */
const NOT_TEXT = [
  "checkbox",
  "radio",
  "button",
  "submit",
  "reset",
  "image",
  "file",
  "range",
  "color",
];

/** Whether the target takes text, so that a shortcut must not be taken from it. */
export function isEditable(target: EventTarget | null): boolean {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable ||
      target.closest("textarea, select") !== null ||
      (target instanceof HTMLInputElement && !NOT_TEXT.includes(target.type)))
  );
}

/** Whether a modal dialog is open: the page behind it is not for shortcuts. */
export function dialogIsOpen(): boolean {
  return document.querySelector("dialog[open]") !== null;
}
