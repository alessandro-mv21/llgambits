/**
 * The rows of the presentation: which looks the file can hold, where each is
 * in the document, and the edits that keep the file to what the designer set.
 */
import type { PresentationFile } from "../content/types";
import type { Doc } from "../editor/document.svelte";
import { get, remove, set } from "../forms/paths";
import type { Kind } from "../kinds";
import { displayName, type LibraryEntry } from "../state/project.svelte";
import {
  badgeFor,
  tokenFor,
  zoneFor,
  type ResolvedBadge,
  type ResolvedToken,
  type ResolvedZone,
  type TokenModel,
} from "./look";

/** The maps of `presentation.json` that hold the looks of the library's contents. */
export type LookSection = "units" | "statuses" | "elements" | "zones";

/** Where a look is in the file. */
export type LookAddress =
  | { section: LookSection; id: string }
  | { section: "scenario_units"; scenario: string; id: string };

const SECTIONS: Partial<Record<Kind, LookSection>> = {
  units: "units",
  statuses: "statuses",
  elements: "elements",
  zones: "zones",
};

/** The section that holds the looks of a kind of content; null for a kind that has none. */
export function sectionOf(kind: string): LookSection | null {
  return SECTIONS[kind as Kind] ?? null;
}

/** Where a look is in the document, as a path. */
export function lookPath(address: LookAddress): string[] {
  return address.section === "scenario_units"
    ? [address.section, address.scenario, address.id]
    : [address.section, address.id];
}

/** A string that tells a look from every other: `units/knight`, `scenario_units/arena/pippo`. */
export function lookKey(address: LookAddress): string {
  return lookPath(address).join("/");
}

/** The look at an address as the document has it: only the fields that are set; undefined when there is none. */
export function lookAt(
  doc: Doc | null,
  address: LookAddress,
): Record<string, unknown> | undefined {
  const look = get(doc, lookPath(address));
  return typeof look === "object" && look !== null
    ? (look as Record<string, unknown>)
    : undefined;
}

/** Takes a look out of the document, and the scenario's map when that leaves it empty. */
export function removeLook(doc: Doc, address: LookAddress): Doc {
  const next = remove(doc, lookPath(address));
  if (address.section !== "scenario_units") return next;
  const left = get(next, [address.section, address.scenario]);
  return typeof left === "object" &&
    left !== null &&
    Object.keys(left).length === 0
    ? remove(next, [address.section, address.scenario])
    : next;
}

/**
 * Sets one field of a look, or takes it out so that the default applies. A
 * look left with no field is taken out too, so that the file holds only what
 * the designer set.
 *
 * Args:
 *   doc: The document.
 *   address: The look.
 *   field: The field (`colour`, `icon`...).
 *   value: What to put; undefined for the default.
 *
 * Returns:
 *   The new document; `doc` itself when the field has that value already.
 */
export function setLookField(
  doc: Doc,
  address: LookAddress,
  field: string,
  value: string | undefined,
): Doc {
  const current = lookAt(doc, address);
  if (current?.[field] === value) return doc;
  const look = { ...current };
  if (value === undefined) delete look[field];
  else look[field] = value;
  return Object.keys(look).length === 0
    ? removeLook(doc, address)
    : set(doc, lookPath(address), look);
}

/** What the project has, by what the looks are keyed on. */
export interface Known {
  /** The ids of the library's contents of each section. */
  ids: Record<LookSection, ReadonlySet<string>>;
  /**
   * The ids of the units of each scenario of the library; a scenario whose
   * units could not be read, or are not read yet, has none listed, and its
   * looks count as used.
   */
  units: Readonly<Record<string, ReadonlySet<string> | undefined>>;
  /** The ids of the library's scenarios. */
  scenarios: ReadonlySet<string>;
}

/** The looks of the file that nothing in the project has any more, in the file's order. */
export function unusedLooks(doc: Doc | null, known: Known): LookAddress[] {
  const found: LookAddress[] = [];
  const keysOf = (path: string[]) => {
    const value = get(doc, path);
    return typeof value === "object" && value !== null
      ? Object.keys(value)
      : [];
  };
  for (const section of ["units", "statuses", "elements", "zones"] as const) {
    for (const id of keysOf([section])) {
      if (!known.ids[section].has(id)) found.push({ section, id });
    }
  }
  for (const scenario of keysOf(["scenario_units"])) {
    const units = known.units[scenario];
    for (const id of keysOf(["scenario_units", scenario])) {
      if (!known.scenarios.has(scenario) || (units && !units.has(id))) {
        found.push({ section: "scenario_units", scenario, id });
      }
    }
  }
  return found;
}

/** The unit models of the library in its order, which is what picks their default look. */
export function unitModels(library: readonly LibraryEntry[]): TokenModel[] {
  return library
    .filter((entry) => entry.kind === "units")
    .map((entry) => ({ id: entry.id, name: displayName(entry) }));
}

/** A look as it is drawn, with what it is a look of. */
export type Resolved =
  | { kind: "token"; look: ResolvedToken }
  | { kind: "badge"; look: ResolvedBadge }
  | { kind: "zone"; look: ResolvedZone };

/**
 * The look at an address as the board draws it: what the file sets over what
 * it leaves to the defaults.
 *
 * Args:
 *   file: The presentation.
 *   address: The look.
 *   who: The name of what it is the look of, and for a scenario unit the id of
 *     its unit model.
 *   models: See `unitModels`.
 *   images: The names of the project's images.
 */
export function resolveLook(
  file: PresentationFile,
  address: LookAddress,
  who: { name: string; model: string | null },
  models: readonly TokenModel[],
  images: readonly string[],
): Resolved {
  switch (address.section) {
    case "units":
      return {
        kind: "token",
        look: tokenFor(
          file,
          null,
          { id: address.id, model: address.id, name: who.name },
          models,
          images,
        ),
      };
    case "scenario_units":
      return {
        kind: "token",
        look: tokenFor(
          file,
          address.scenario,
          { id: address.id, model: who.model, name: who.name },
          models,
          images,
        ),
      };
    case "statuses":
    case "elements":
      return {
        kind: "badge",
        look: badgeFor(address.section, address.id, who.name, file),
      };
    case "zones":
      return { kind: "zone", look: zoneFor(address.id, file) };
  }
}
