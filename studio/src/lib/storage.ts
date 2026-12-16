/**
 * The browser's `sessionStorage`, or null when the browser denies access to
 * it (touching the property can throw, for instance with cookies blocked).
 */
export function browserSessionStorage(): Storage | null {
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
}
