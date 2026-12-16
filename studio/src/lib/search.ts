/**
 * Fuzzy matching for the command palette.
 *
 * A query matches a text when its letters appear in the text in the same
 * order, not necessarily next to each other, ignoring case: "fb" matches
 * "Fireball". Among the matches, the better ones are those where the letters
 * sit at the start of the text, at the start of words, or right after each
 * other ("fire" ranks "Fire" above "Open skill Fireball").
 */

const BASE = 1;
const CONSECUTIVE = 5;
const WORD_START = 8;
const TEXT_START = 10;
/** Per character of the text, to prefer the shorter of two equal matches. */
const LENGTH_PENALTY = 0.001;

function isWordStart(text: string, index: number): boolean {
  return index === 0 || !/[\p{L}\p{N}]/u.test(text[index - 1]);
}

/**
 * How well a query matches a text.
 *
 * Args:
 *   query: What the user typed; empty matches everything.
 *   text: The text to look in.
 *
 * Returns:
 *   null when the letters of the query do not appear in order in the text
 *   (case-insensitive); otherwise a number, higher for a better match. Every
 *   matched letter scores 1, with a bonus when it starts the text, when it
 *   starts a word, and when it follows the previous matched letter directly.
 *   The letters are placed where the total is highest.
 */
export function score(query: string, text: string): number | null {
  const q = query.toLowerCase();
  const t = text.toLowerCase();
  if (q.length === 0) return 0;
  if (q.length > t.length) return null;

  // best[j]: the highest score with the current query letter on text[j].
  let best: (number | null)[] = [];
  for (let i = 0; i < q.length; i++) {
    const next: (number | null)[] = new Array(t.length).fill(null);
    // The best score of the previous letter on any position before j - 1.
    let earlier: number | null = null;
    for (let j = 0; j < t.length; j++) {
      if (j >= 2 && i > 0) {
        const candidate = best[j - 2];
        if (candidate !== null && (earlier === null || candidate > earlier)) {
          earlier = candidate;
        }
      }
      if (t[j] !== q[i]) continue;
      let letter = BASE;
      if (j === 0) letter += TEXT_START;
      if (isWordStart(t, j)) letter += WORD_START;
      let before: number | null = 0;
      if (i > 0) {
        const adjacent = j >= 1 ? best[j - 1] : null;
        before = earlier;
        if (
          adjacent !== null &&
          (before === null || adjacent + CONSECUTIVE > before)
        ) {
          before = adjacent + CONSECUTIVE;
        }
      }
      if (before !== null) next[j] = before + letter;
    }
    best = next;
  }

  let top: number | null = null;
  for (const value of best) {
    if (value !== null && (top === null || value > top)) top = value;
  }
  return top === null ? null : top - t.length * LENGTH_PENALTY;
}

/**
 * The items that match the query, best first.
 *
 * Args:
 *   query: What the user typed; empty keeps every item.
 *   items: The candidates.
 *   text: The text of an item to match against.
 *
 * Returns:
 *   The matching items by descending `score`; items with the same score keep
 *   the order they were given in.
 */
export function rank<T>(
  query: string,
  items: T[],
  text: (item: T) => string,
): T[] {
  const scored: { item: T; value: number }[] = [];
  for (const item of items) {
    const value = score(query, text(item));
    if (value !== null) scored.push({ item, value });
  }
  // Array.prototype.sort is stable, so ties keep their order.
  scored.sort((a, b) => b.value - a.value);
  return scored.map((entry) => entry.item);
}
