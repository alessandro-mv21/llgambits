import { KINDS, kindTitle, type Kind } from "./kinds";
import { displayName, type LibraryEntry } from "./state/project.svelte";

/** The entries of one kind, as the library shows them. */
export interface LibraryGroup {
  /** Kind as the API names it (the folder, in the plural). */
  kind: Kind;
  /** Heading of the kind ("Statuses"). */
  label: string;
  entries: LibraryEntry[];
}

const collator = new Intl.Collator("en", {
  sensitivity: "base",
  numeric: true,
});

function byNameThenId(a: LibraryEntry, b: LibraryEntry): number {
  return (
    collator.compare(displayName(a), displayName(b)) ||
    (a.id < b.id ? -1 : a.id > b.id ? 1 : 0)
  );
}

/**
 * Groups the library by kind, for the tree.
 *
 * Every kind is present, in the engine's order, even with no entries. The
 * entries of a kind are sorted by display name (case-insensitive, numbers by
 * value) and then by id.
 *
 * Args:
 *   entries: The entries of the library.
 *   query: Keeps the entries whose name or id contains it, ignoring case and
 *     the spaces around it. Empty keeps all.
 *   problemsOnly: Keeps only the entries that have problems.
 */
export function groupLibrary(
  entries: LibraryEntry[],
  query: string,
  problemsOnly: boolean,
): LibraryGroup[] {
  const needle = query.trim().toLowerCase();
  const kept = entries.filter(
    (entry) =>
      (!problemsOnly || entry.problems > 0) &&
      (needle === "" ||
        displayName(entry).toLowerCase().includes(needle) ||
        entry.id.toLowerCase().includes(needle)),
  );
  return KINDS.map((kind) => ({
    kind,
    label: kindTitle(kind),
    entries: kept.filter((e) => e.kind === kind).sort(byNameThenId),
  }));
}

/** An `unplayable_reason` taken apart. */
export interface UnplayableReason {
  /** The file the reason starts with; null when it starts with none of the library's. */
  path: string | null;
  /** The content of that file; null when `path` is. */
  ref: { kind: Kind; id: string } | null;
  /** What follows the file (`field: message`), or the whole reason without a file. */
  rest: string;
}

/**
 * Takes apart the reason a scenario is unplayable, which the server writes as
 * `<path>: <field>: <message>` (the field is left out when the problem is
 * about the whole file), so that the file can be linked.
 *
 * Args:
 *   reason: The `unplayable_reason` of a library entry.
 *   entries: The entries of the library, whose `path` is looked for at the
 *     start of the reason. The longest match wins.
 */
export function parseUnplayableReason(
  reason: string,
  entries: Pick<LibraryEntry, "kind" | "id" | "path">[],
): UnplayableReason {
  let found: (typeof entries)[number] | null = null;
  for (const entry of entries) {
    if (
      reason.startsWith(`${entry.path}: `) &&
      (found === null || entry.path.length > found.path.length)
    ) {
      found = entry;
    }
  }
  if (found === null) return { path: null, ref: null, rest: reason };
  return {
    path: found.path,
    ref: { kind: found.kind, id: found.id },
    rest: reason.slice(found.path.length + 2),
  };
}

/** Last key of a field path such as `effects[0].effect.power`, without indices. */
function segments(field: string): string[] {
  return field
    .split(".")
    .map((part) => part.replace(/\[\d+\]/g, ""))
    .filter((part) => part !== "");
}

function lineAt(text: string, offset: number): number {
  let line = 1;
  for (let i = text.indexOf("\n"); i !== -1 && i < offset;) {
    line += 1;
    i = text.indexOf("\n", i + 1);
  }
  return line;
}

/**
 * Finds the line of a field of a JSON file, for marking it in the text. A
 * best effort: the file may not be valid JSON, and the key may occur more than
 * once.
 *
 * Each segment of the path (indices dropped) is looked for as a key
 * (`"name":`), starting after the previous one, so `effects[0].effect.power`
 * finds the `power` inside `effects`. If that fails, the last segment is
 * looked for from the start of the text.
 *
 * Args:
 *   text: The file's text.
 *   field: Path of the field, as the problems give it (`effects[0].power`).
 *
 * Returns:
 *   The line, counted from 1; null for an empty path (the file as a whole) or
 *   when the key is not in the text.
 */
export function findFieldLine(text: string, field: string): number | null {
  const keys = segments(field);
  if (keys.length === 0) return null;
  const find = (key: string, from: number): number => {
    const pattern = new RegExp(
      `"${key.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}"\\s*:`,
      "g",
    );
    pattern.lastIndex = from;
    const match = pattern.exec(text);
    return match ? match.index : -1;
  };
  let offset = 0;
  let found = true;
  for (const key of keys) {
    const at = find(key, offset);
    if (at < 0) {
      found = false;
      break;
    }
    offset = at + 1;
  }
  if (found) return lineAt(text, offset - 1);
  const last = find(keys[keys.length - 1], 0);
  return last < 0 ? null : lineAt(text, last);
}
