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
