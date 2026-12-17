import type { Kind } from "../kinds";

/** A top-level list of a definition, shown in the centre entry by entry. */
export interface EntryListLayout {
  /** The key of the list in the definition. */
  field: string;
  /** One entry of it, as a sentence calls it: "Incomplete effect". */
  singular: string;
}

/** What the centre of the editor shows of a kind of content. */
export interface Layout {
  /**
   * The lists whose entries read as sentences, each selected and edited on
   * its own. These are the lists the server describes entry by entry
   * (`ENTRY_LISTS` in `src/engine/content/sentences.py`), which the studio
   * cannot read from the server: a test compares them with the schemas.
   */
  lists: readonly EntryListLayout[];
  /**
   * The lists of ids and the maps shown as chips. They are edited in the
   * form of the definition, like its other fields.
   */
  chips: readonly string[];
  /**
   * Whether the centre shows the battlefield above the lists: the board the
   * definition's `board` field describes, or, when it has none, its units as
   * cards. The field is edited there, not in the form of the definition.
   */
  battlefield?: boolean;
}

const list = (field: string, singular: string): EntryListLayout => ({
  field,
  singular,
});

/** The layout of the editor of each kind of content. */
export const LAYOUTS: Readonly<Record<Kind, Layout>> = {
  elements: { lists: [], chips: [] },
  resources: { lists: [], chips: [] },
  statuses: {
    lists: [list("modifiers", "modifier"), list("reactions", "reaction")],
    chips: [],
  },
  passives: {
    lists: [list("modifiers", "modifier"), list("reactions", "reaction")],
    chips: [],
  },
  skills: {
    lists: [list("effects", "effect"), list("costs", "cost")],
    chips: [],
  },
  zones: { lists: [list("reactions", "reaction")], chips: [] },
  units: { lists: [], chips: ["skills", "passives", "resources"] },
  scenarios: {
    lists: [
      list("units", "unit"),
      list("reserve", "unit"),
      list("objectives", "objective"),
      list("direction", "reaction"),
    ],
    chips: ["variables"],
    battlefield: true,
  },
};

/** Keys every definition has that no form edits: the format and the id. */
const FILE_KEYS = ["format", "id"];

/**
 * The properties the form of the definition leaves out: the file's own keys
 * (the id changes only through Rename), the lists the centre edits and the
 * board when the centre shows it.
 */
export function hiddenInHeader(kind: Kind): string[] {
  const layout = LAYOUTS[kind];
  return [
    ...FILE_KEYS,
    ...layout.lists.map((entries) => entries.field),
    ...(layout.battlefield ? ["board"] : []),
  ];
}

/** An entry of a list, as a path into the definition. */
export interface EntryRef {
  list: string;
  index: number;
  /** Path of the entry: `effects[1]`. */
  path: string;
  /** The rest of the field, inside the entry: `effect.power`; empty for the entry. */
  rest: string;
}

/**
 * Finds the entry a field of a problem belongs to.
 *
 * Args:
 *   kind: The kind of content.
 *   field: A field path as the problems give it: `effects[1].effect.power`.
 *
 * Returns:
 *   The entry; null for a field of the definition itself, or of a list that
 *   is not shown entry by entry.
 */
export function entryOfField(kind: Kind, field: string): EntryRef | null {
  const match = /^([^.[\]]+)\[(\d+)\](?:\.(.*))?$/.exec(field);
  if (match === null) return null;
  const [, name, index, rest] = match;
  if (!LAYOUTS[kind].lists.some((entries) => entries.field === name)) {
    return null;
  }
  return {
    list: name,
    index: Number(index),
    path: `${name}[${index}]`,
    rest: rest ?? "",
  };
}
