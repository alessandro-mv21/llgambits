/**
 * Reads the JSON Schemas of the content kinds (`src/lib/content/schemas.json`)
 * the way a form needs: what kind of control a node asks for, which member of
 * a union a value is, and the smallest value of a new item.
 *
 * The schemas are the engine's own (`src/engine/content/schema.py`). Besides
 * the types they carry `x-refers-to` and `x-unit`, and the engine's tagged
 * unions are plain `oneOf`s (pydantic gives no `discriminator` for them), so a
 * member is told apart by its constant property or by a key only it has.
 */

/** The part of JSON Schema the content schemas use. */
export interface JsonSchema {
  $ref?: string;
  $defs?: Record<string, JsonSchema>;
  title?: string;
  description?: string;
  default?: unknown;
  type?: string;
  const?: unknown;
  enum?: unknown[];
  pattern?: string;
  minimum?: number;
  maximum?: number;
  minItems?: number;
  required?: string[];
  properties?: Record<string, JsonSchema>;
  patternProperties?: Record<string, JsonSchema>;
  items?: JsonSchema;
  prefixItems?: JsonSchema[];
  anyOf?: JsonSchema[];
  oneOf?: JsonSchema[];
  /** What an id names: a kind of content, `who`, `unit`, `variables`, `objectives` or `stats`. */
  "x-refers-to"?: string;
  /** Unit of a number, a list or a map of numbers. */
  "x-unit"?: Unit;
}

/** The unit a number is in, as the schemas say it. */
export type Unit = "percent" | "turns" | "cells";

/** What a node is, and so which control edits it. */
export type FieldShape =
  | { kind: "text" }
  | { kind: "integer"; minimum?: number; maximum?: number; unit?: Unit }
  | { kind: "boolean" }
  | { kind: "choice"; options: string[] }
  | { kind: "reference"; refersTo: string }
  | { kind: "reference-list"; refersTo: string }
  | { kind: "tuple"; items: JsonSchema[] }
  | { kind: "map"; refersTo?: string; value: JsonSchema }
  | {
      kind: "object";
      properties: Record<string, JsonSchema>;
      required: string[];
    }
  | { kind: "list"; item: JsonSchema; minItems: number }
  | { kind: "union"; members: JsonSchema[] }
  | { kind: "nullable"; inner: JsonSchema }
  | { kind: "constant"; value: unknown }
  | { kind: "unsupported" };

const DEFS = "#/$defs/";

/**
 * Follows a `$ref` to the definition it names.
 *
 * Args:
 *   root: The schema of a kind, which holds the `$defs`.
 *   node: A node of it.
 *
 * Returns:
 *   The definition, with what the node says next to the reference (a
 *   description of the property, a default) laid over it; the node itself if
 *   it has no reference.
 */
export function resolve(root: JsonSchema, node: JsonSchema): JsonSchema {
  if (node.$ref === undefined) return node;
  const { $ref, ...beside } = node;
  const name = $ref.startsWith(DEFS) ? $ref.slice(DEFS.length) : undefined;
  const target = name === undefined ? undefined : root.$defs?.[name];
  if (target === undefined) throw new Error(`Unknown reference ${$ref}`);
  return { ...resolve(root, target), ...beside };
}

/**
 * Links a schema: every `$ref` is replaced by the definition it names, so a
 * node can be read without the root at hand. A definition is one object
 * wherever it is used, which makes the schema of a recursive one (a condition
 * holds conditions) a cycle: walk it with care, and never serialise it.
 *
 * Every node it makes is marked as linked, and so is a copy of one (what
 * `describe` passes on to a wrapped node), so a node taken from a linked
 * schema can be given to `link` again and comes back as it is. The node made
 * of a definition also remembers its name (see `definitionOf`).
 *
 * Args:
 *   root: The schema of a kind, with its `$defs`; or any node of a linked one.
 *
 * Returns:
 *   The linked schema, without `$defs`; the same one for the same root.
 */
export function link(root: JsonSchema): JsonSchema {
  if (LINKED in root) return root;
  const known = linked.get(root);
  if (known) return known;
  const targets = new Map<string, JsonSchema>();
  const visit = (node: JsonSchema): JsonSchema => {
    if (node.$ref === undefined) return visitAll(node);
    const { $ref, ...beside } = node;
    let target = targets.get($ref);
    if (target === undefined) {
      target = mark({});
      (target as Record<symbol, unknown>)[DEFINITION] = $ref.slice(DEFS.length);
      targets.set($ref, target);
      Object.assign(target, visitAll(resolve(root, { $ref })));
    }
    return Object.keys(beside).length > 0 ? { ...target, ...beside } : target;
  };
  const visitAll = (node: JsonSchema): JsonSchema => {
    const out: Record<string, unknown> = {};
    for (const [key, value] of Object.entries(node)) {
      if (key !== "$defs") out[key] = visitChildren(key, value);
    }
    return mark(out as JsonSchema);
  };
  const visitChildren = (key: string, value: unknown): unknown => {
    if (key === "properties" || key === "patternProperties") {
      return Object.fromEntries(
        Object.entries(value as Record<string, JsonSchema>).map(
          ([name, node]) => [name, visit(node)],
        ),
      );
    }
    if (key === "items") return visit(value as JsonSchema);
    if (key === "anyOf" || key === "oneOf" || key === "prefixItems") {
      return (value as JsonSchema[]).map(visit);
    }
    return value;
  };
  const result = visitAll(root);
  linked.set(root, result);
  return result;
}

const linked = new WeakMap<JsonSchema, JsonSchema>();

/** Marks a node as made by `link`; a spread copy of it keeps the mark. */
const LINKED = Symbol("linked");

/** Holds the name of the definition a linked node was made of; copies keep it. */
const DEFINITION = Symbol("definition");

/**
 * Tells which definition of the schema a linked node is: `TriggerDef`,
 * `SkillEffectEntry`... The name outlives what the properties write over the
 * node (a title, a description) and what `describe` copies onto a wrapped one,
 * which its `title` does not.
 *
 * Args:
 *   node: A node of a linked schema.
 *
 * Returns:
 *   The name in `$defs`; undefined for a node that is written inline.
 */
export function definitionOf(node: JsonSchema): string | undefined {
  return (node as Record<symbol, string | undefined>)[DEFINITION];
}

function mark(node: JsonSchema): JsonSchema {
  (node as Record<symbol, unknown>)[LINKED] = true;
  return node;
}

const NOTES = ["title", "description", "x-refers-to", "x-unit"] as const;

/** Lays what a wrapper says about a property over the node it wraps. */
function annotate(node: JsonSchema, wrapper: JsonSchema): JsonSchema {
  const notes = Object.fromEntries(
    NOTES.filter((key) => wrapper[key] !== undefined).map((key) => [
      key,
      wrapper[key],
    ]),
  );
  return { ...node, ...notes };
}

/** Lays the unit of a list or a map of numbers over what it holds. */
function holding(node: JsonSchema, container: JsonSchema): JsonSchema {
  const unit = container["x-unit"];
  return unit !== undefined && node["x-unit"] === undefined
    ? { ...node, "x-unit": unit }
    : node;
}

/**
 * Tells what a node is, so the right control can edit it.
 *
 * The node has to be linked (see `link`). What a nullable property says
 * (title, description, `x-refers-to`, `x-unit`) is passed on to the node it
 * wraps, and the unit of a list or a map to what it holds.
 *
 * Args:
 *   node: A node of a linked schema.
 *
 * Returns:
 *   Its shape; `unsupported` for a node no control is written for.
 */
export function describe(node: JsonSchema): FieldShape {
  if (node.$ref !== undefined) return { kind: "unsupported" };
  if (node.const !== undefined) return { kind: "constant", value: node.const };
  if (node.anyOf !== undefined) {
    const rest = node.anyOf.filter((member) => member.type !== "null");
    return rest.length === 1 && node.anyOf.length === 2
      ? { kind: "nullable", inner: annotate(rest[0], node) }
      : { kind: "unsupported" };
  }
  if (node.oneOf !== undefined) return { kind: "union", members: node.oneOf };
  if (node.enum !== undefined) {
    return { kind: "choice", options: node.enum.map(String) };
  }
  const refersTo = node["x-refers-to"];
  switch (node.type) {
    case "string":
      return refersTo === undefined
        ? { kind: "text" }
        : { kind: "reference", refersTo };
    case "integer":
      return {
        kind: "integer",
        minimum: node.minimum,
        maximum: node.maximum,
        unit: node["x-unit"],
      };
    case "boolean":
      return { kind: "boolean" };
    case "array":
      if (node.prefixItems !== undefined)
        return { kind: "tuple", items: node.prefixItems };
      if (node.items === undefined) return { kind: "unsupported" };
      return refersTo !== undefined && node.items.type === "string"
        ? { kind: "reference-list", refersTo }
        : {
            kind: "list",
            item: holding(node.items, node),
            minItems: node.minItems ?? 0,
          };
    case "object": {
      const [value] = Object.values(node.patternProperties ?? {});
      if (value !== undefined)
        return { kind: "map", refersTo, value: holding(value, node) };
      return node.properties === undefined
        ? { kind: "unsupported" }
        : {
            kind: "object",
            properties: node.properties,
            required: node.required ?? [],
          };
    }
    default:
      return { kind: "unsupported" };
  }
}

/**
 * Tells whether a shape is edited by a single input or select, which is then
 * what the label of the field points to, and which can be shown empty.
 */
export function isScalar(shape: FieldShape): boolean {
  return ["text", "integer", "boolean", "choice", "reference"].includes(
    shape.kind,
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** The constant property of a member of a union (`type`, `quantity`), if it has one. */
function tag(member: JsonSchema): [string, unknown] | undefined {
  return Object.entries(member.properties ?? {})
    .map(([name, property]): [string, unknown] => [name, property.const])
    .find(([, value]) => value !== undefined);
}

/**
 * The key that tells a member of a union from the others when it has no tag:
 * the first required one that no other member has.
 */
function marker(member: JsonSchema, members: JsonSchema[]): string | undefined {
  return (member.required ?? []).find((key) =>
    members.every(
      (other) => other === member || !(key in (other.properties ?? {})),
    ),
  );
}

/**
 * Finds which member of a union a value is.
 *
 * A member with a constant property (`type` of an effect, `quantity` of a
 * quantity) is the one whose constant the value has. Any other (a condition)
 * is the one whose marker key the value has: the first required key that no
 * other member has (`all`, `any`, `not`, `compare`, `has_status`...).
 *
 * Args:
 *   union: A node of a linked schema with a `oneOf`.
 *   value: What the file holds there.
 *
 * Returns:
 *   The index of the member; null if the value is none of them (empty, or of a
 *   type the engine does not have).
 */
export function variantOf(union: JsonSchema, value: unknown): number | null {
  const members = union.oneOf ?? [];
  if (!isRecord(value)) return null;
  const index = members.findIndex((member) => {
    const tagged = tag(member);
    if (tagged !== undefined) return value[tagged[0]] === tagged[1];
    const key = marker(member, members);
    return key !== undefined && key in value;
  });
  return index < 0 ? null : index;
}

/** Writes a name of the schema for a person: `has_status` is "Has status". */
export function humanize(name: string): string {
  const words = name.replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/**
 * Names a member of a union for a person: its tag (`apply_status` is "Apply
 * status") or its marker key.
 *
 * Args:
 *   union: A node of a linked schema with a `oneOf`.
 *   index: Index of the member.
 */
export function variantLabel(union: JsonSchema, index: number): string {
  const members = union.oneOf ?? [];
  const member = members[index];
  const tagged = tag(member);
  return humanize(
    String(tagged?.[1] ?? marker(member, members) ?? member.title ?? index),
  );
}

/**
 * Builds the smallest value of a node, for a new item.
 *
 * An object has its required properties only, each at its own blank; a number
 * is its minimum if that is above zero, else 0; a text is empty; a choice is
 * the first option; a nullable is null; a union is its first member. A
 * required id left empty is a problem the engine will report until it is
 * chosen.
 *
 * Args:
 *   node: A node of a linked schema.
 */
export function blank(node: JsonSchema): unknown {
  const shape = describe(node);
  switch (shape.kind) {
    case "constant":
      return shape.value;
    case "integer":
      return shape.minimum !== undefined && shape.minimum > 0
        ? shape.minimum
        : 0;
    case "boolean":
      return false;
    case "choice":
      return shape.options[0];
    case "object":
      return Object.fromEntries(
        shape.required.map((name) => [name, blank(shape.properties[name])]),
      );
    case "tuple":
      return shape.items.map(blank);
    case "list":
      return [];
    case "map":
      return {};
    case "union":
      return blank(shape.members[0]);
    case "nullable":
      return null;
    case "unsupported":
      return null;
    case "text":
    case "reference":
      return "";
    case "reference-list":
      return [];
  }
}
