/**
 * The most characters of an id the studio accepts, the server's
 * `MAX_ID_LENGTH` (`src/studio/templates.py`): an id names a file.
 */
export const MAX_ID_LENGTH = 64;

/** Characters of an id kept free for the `_2`, `_3`... that makes it unique. */
export const NUMBER_ROOM = 8;

/**
 * Why a text is not a valid id in words, whatever it is the id of: lowercase
 * letters, digits and underscores, at most `MAX_ID_LENGTH` of them. Null when
 * it is one. An empty text is not judged here.
 */
export function shapeProblem(text: string): string | null {
  if (!/^[a-z0-9_]+$/.test(text)) {
    return "Use lowercase letters, digits and underscores.";
  }
  if (text.length > MAX_ID_LENGTH) {
    return `Use at most ${MAX_ID_LENGTH} characters.`;
  }
  return null;
}
