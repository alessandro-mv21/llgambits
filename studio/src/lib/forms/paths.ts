/**
 * Paths into the JSON of a definition, as the engine writes the `field` of a
 * problem: names joined by dots and indices in brackets
 * (`effects[0].effect.power`). A path is the list of its steps, a name for an
 * object and a number for a list.
 */
export type Path = readonly (string | number)[];

const STEP = /([^.[\]]+)|\[(\d+)\]/g;

/**
 * Takes a path apart.
 *
 * Args:
 *   text: The path as the engine writes it; empty for the whole definition.
 */
export function parsePath(text: string): Path {
  return [...text.matchAll(STEP)].map((step) =>
    step[1] !== undefined ? step[1] : Number(step[2]),
  );
}

/** Writes a path the way the engine does; the inverse of `parsePath`. */
export function formatPath(path: Path): string {
  return path.reduce<string>(
    (text, step) =>
      typeof step === "number"
        ? `${text}[${step}]`
        : text === ""
          ? step
          : `${text}.${step}`,
    "",
  );
}

type Container = Record<string | number, unknown>;

function isContainer(value: unknown): value is Container {
  return typeof value === "object" && value !== null;
}

/** Gives the value at a path, or undefined where there is nothing. */
export function get(data: unknown, path: Path): unknown {
  let value = data;
  for (const step of path) {
    if (!isContainer(value)) return undefined;
    value = value[step];
  }
  return value;
}

function copy(value: unknown, step: string | number): Container {
  if (Array.isArray(value)) return [...value] as unknown as Container;
  if (isContainer(value)) return { ...value };
  return (typeof step === "number" ? [] : {}) as Container;
}

/**
 * Puts a value at a path, without changing the data.
 *
 * What is on the way to the path is copied and the rest is shared with the
 * data given, so that an unchanged part is the same object. What is missing on
 * the way is made: an object for a name, a list for an index.
 *
 * Args:
 *   data: What to change.
 *   path: Where to put the value; the empty path replaces the data.
 *   value: What to put; undefined removes a key.
 *
 * Returns:
 *   The new data; `data` itself if the value is already there.
 */
export function set<T>(data: T, path: Path, value: unknown): T {
  if (Object.is(get(data, path), value)) return data;
  const [step, ...rest] = path;
  if (step === undefined) return value as T;
  const next = copy(data, step);
  const inner = rest.length
    ? set((data as Container | undefined)?.[step], rest, value)
    : value;
  if (inner === undefined && !Array.isArray(next)) delete next[step];
  else next[step] = inner;
  return next as T;
}

/**
 * Takes out the key or the item at a path, without changing the data.
 *
 * Returns:
 *   The new data, `data` itself if there was nothing there. The items of a
 *   list that follow the one removed move up.
 */
export function remove<T>(data: T, path: Path): T {
  const parent = get(data, path.slice(0, -1));
  const step = path[path.length - 1];
  if (!isContainer(parent) || !(step in parent)) return data;
  if (!Array.isArray(parent)) return set(data, path, undefined);
  return set(
    data,
    path.slice(0, -1),
    parent.filter((_, i) => i !== step),
  );
}

/**
 * Moves an item of a list to another place, without changing the data.
 *
 * Args:
 *   data: What to change.
 *   list: Path of the list.
 *   from: Index of the item.
 *   to: Index it takes; the items in between shift by one.
 *
 * Returns:
 *   The new data; `data` itself if either index is outside the list or they
 *   are the same.
 */
export function move<T>(data: T, list: Path, from: number, to: number): T {
  const items = get(data, list);
  if (
    !Array.isArray(items) ||
    from === to ||
    from < 0 ||
    to < 0 ||
    from >= items.length ||
    to >= items.length
  ) {
    return data;
  }
  const next = [...items];
  next.splice(to, 0, ...next.splice(from, 1));
  return set(data, list, next);
}
