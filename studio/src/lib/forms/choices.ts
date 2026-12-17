import { kindSchemas } from "../content/schemas";
import { displayName, type LibraryEntry } from "../state/project.svelte";
import { humanize } from "./schema";

/** Something a reference can point to: the id it is written as, and its name. */
export interface Choice {
  id: string;
  label: string;
}

/**
 * What the references of a form can point to, by what the schema says they
 * refer to (`x-refers-to`): a kind of content (`skills`, `statuses`...), or
 * `unit`, `variables` and `objectives`, which are those of the scenario being
 * edited and are left out elsewhere.
 */
export type Choices = Readonly<Record<string, readonly Choice[]>>;

/** The units a reference can name without an id: the roles in an event. */
const ROLES = ["bearer", "other", "cause", "subject"];

/** The statistics every unit has; the resistances are the map `Stats` holds. */
const BASE_STATS = Object.keys(
  kindSchemas.units.$defs?.Stats.properties ?? {},
).filter((name) => name !== "resistances");

/**
 * Lists the contents of the library as choices, by kind.
 *
 * Args:
 *   entries: The entries of the library; a kind with none is left out.
 */
export function choicesFromLibrary(
  entries: readonly Pick<LibraryEntry, "kind" | "id" | "name">[],
): Record<string, Choice[]> {
  const choices: Record<string, Choice[]> = {};
  for (const entry of entries) {
    (choices[entry.kind] ??= []).push({
      id: entry.id,
      label: displayName(entry),
    });
  }
  return choices;
}

/**
 * Lists what a reference of a kind can point to.
 *
 * Args:
 *   kind: The `x-refers-to` of the field.
 *   choices: What the form was given.
 *
 * Returns:
 *   For `who`, the roles and then the units of the scenario; for `stats`, the
 *   base statistics and the resistance to each element; for any other kind,
 *   what was given for it, or nothing.
 */
export function referenceChoices(kind: string, choices: Choices): Choice[] {
  if (kind === "who") {
    return [
      ...ROLES.map((id) => ({ id, label: humanize(id) })),
      ...(choices.unit ?? []),
    ];
  }
  if (kind === "stats") {
    return [
      ...BASE_STATS.map((id) => ({ id, label: humanize(id) })),
      ...(choices.elements ?? []).map((element) => ({
        id: `resistance.${element.id}`,
        label: `Resistance to ${element.label}`,
      })),
    ];
  }
  return [...(choices[kind] ?? [])];
}
