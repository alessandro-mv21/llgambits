/** True on macOS, where the Alt key is called Option. */
export const isMac =
  typeof navigator !== "undefined" && /Mac/i.test(navigator.platform);
