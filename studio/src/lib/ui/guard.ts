/**
 * Click handler of a button that is disabled with a reason.
 *
 * Such a button is not natively `disabled` (that would take it out of the tab
 * order and hide the reason from keyboard users); it carries `aria-disabled`
 * and this guard swallows its clicks, which also covers Enter and Space.
 * Calling `preventDefault` keeps a submit button from submitting its form.
 */
export function guardClick<E extends MouseEvent>(
  blocked: boolean,
  handler: ((event: E) => void) | null | undefined,
): (event: E) => void {
  return (event) => {
    if (blocked) {
      event.preventDefault();
      event.stopImmediatePropagation();
      return;
    }
    handler?.(event);
  };
}
