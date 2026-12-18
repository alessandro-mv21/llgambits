/**
 * The values a scenario unit replaces, as plain operations on raw data.
 *
 * A value is named by the path the server uses for it (`name`,
 * `stats.attack`, `stats.resistances.fire`, `skills`, `resources.ap.max`),
 * which is also where it is in the entry of the scenario and in the file of
 * the unit model. A value left out of the entry is the model's.
 */
import { isDoc, type Doc } from "../editor/document.svelte";
import { get, parsePath, remove } from "../forms/paths";

/**
 * Whether a unit model gives a value.
 *
 * Only what the model's file writes counts: a list that is empty, like a
 * number that is left out, gives nothing, and a unit model has no starting
 * hit points, readiness, facing or boss.
 *
 * Args:
 *   model: The file of the unit model; null when there is none.
 *   path: The path of the value.
 */
export function modelGives(model: Doc | null, path: string): boolean {
  if (model === null) return false;
  const value = get(model, parsePath(path));
  if (Array.isArray(value)) return value.length > 0;
  return (
    (typeof value === "string" && value !== "") || typeof value === "number"
  );
}

/**
 * Takes the replacement of a value out of an entry of the scenario, so that
 * the unit has the model's again. The objects it leaves empty go too
 * (`stats: {}`, `resources: {rage: {}}`), as the engine's writer would never
 * write them.
 *
 * Args:
 *   data: The scenario.
 *   entry: The path of the entry in it: `units[0]`.
 *   path: The path of the value inside the entry.
 *
 * Returns:
 *   The new scenario; `data` itself if the entry does not replace the value.
 */
export function useModelsValue(data: Doc, entry: string, path: string): Doc {
  const inside = parsePath(path);
  const at = (depth: number) => [
    ...parsePath(entry),
    ...inside.slice(0, depth),
  ];
  let next = remove(data, at(inside.length));
  if (next === data) return data;
  for (let depth = inside.length - 1; depth > 0; depth--) {
    const parent = get(next, at(depth));
    if (!isDoc(parent) || Object.keys(parent).length > 0) break;
    next = remove(next, at(depth));
  }
  return next;
}
