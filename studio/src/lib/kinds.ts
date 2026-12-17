import type { components } from "./api/schema";

/**
 * A kind of content, taken from the API's description (the `kind` enum of
 * `Entry`), which the server derives from the engine's `KINDS`.
 */
export type Kind = components["schemas"]["Entry"]["kind"];

/**
 * The kinds of content in the engine's order (`KINDS` in `catalog.py`).
 *
 * A kind the API has and this list lacks (or the reverse) fails type-check.
 */
export const KINDS = [
  "elements",
  "resources",
  "statuses",
  "passives",
  "skills",
  "zones",
  "units",
  "scenarios",
] as const satisfies readonly Kind[];

/** Resolves to `true` only when `KINDS` lists every kind of the API. */
type AllKinds =
  Exclude<Kind, (typeof KINDS)[number]> extends never ? true : never;
export const allKinds: AllKinds = true;

/** Heading of each kind, in the plural. */
const PLURAL: Record<Kind, string> = {
  elements: "Elements",
  resources: "Resources",
  statuses: "Statuses",
  passives: "Passives",
  skills: "Skills",
  zones: "Zones",
  units: "Unit models",
  scenarios: "Scenarios",
};

/** Singular name of each kind of content, for sentences ("Open skill Fireball"). */
const SINGULAR: Record<Kind, string> = {
  elements: "element",
  resources: "resource",
  statuses: "status",
  passives: "passive",
  skills: "skill",
  zones: "zone",
  units: "unit model",
  scenarios: "scenario",
};

/** Tells whether a string names a kind of content. */
export function isKind(kind: string): kind is Kind {
  return (KINDS as readonly string[]).includes(kind);
}

/**
 * Singular label of a kind as the API names it (the folder, in the plural);
 * an unknown kind is returned as it is.
 */
export function kindLabel(kind: string): string {
  return isKind(kind) ? SINGULAR[kind] : kind;
}

/** Capitalised plural heading of a kind ("Statuses"); unknown kinds as they are. */
export function kindTitle(kind: string): string {
  return isKind(kind) ? PLURAL[kind] : kind;
}
