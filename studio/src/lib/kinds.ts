/** The kinds of content in the engine's order (`KINDS` in `catalog.py`). */
export const KINDS = [
  "elements",
  "resources",
  "statuses",
  "passives",
  "skills",
  "zones",
  "units",
  "scenarios",
] as const;

/** Heading of each kind, in the plural. */
const PLURAL: Record<string, string> = {
  elements: "Elements",
  resources: "Resources",
  statuses: "Statuses",
  passives: "Passives",
  skills: "Skills",
  zones: "Zones",
  units: "Units",
  scenarios: "Scenarios",
};

/** Singular name of each kind of content, for sentences ("Open skill Fireball"). */
const SINGULAR: Record<string, string> = {
  elements: "element",
  resources: "resource",
  statuses: "status",
  passives: "passive",
  skills: "skill",
  zones: "zone",
  units: "unit",
  scenarios: "scenario",
};

/**
 * Singular label of a kind as the API names it (the folder, in the plural);
 * an unknown kind is returned as it is.
 */
export function kindLabel(kind: string): string {
  return SINGULAR[kind] ?? kind;
}

/** Capitalised plural heading of a kind ("Statuses"); unknown kinds as they are. */
export function kindTitle(kind: string): string {
  return PLURAL[kind] ?? kind;
}
