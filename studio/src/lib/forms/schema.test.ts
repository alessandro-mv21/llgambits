import { describe, expect, it } from "vitest";
import { kindSchemas } from "../content/schemas";
import {
  blank,
  describe as shapeOf,
  link,
  definitionOf,
  resolve,
  variantOf,
  type JsonSchema,
} from "./schema";

const skills = kindSchemas.skills;
const linked = link(skills);

/** The linked schema of a property of a definition, found by its path. */
function at(root: JsonSchema, ...names: string[]): JsonSchema {
  let node = root;
  for (const name of names) {
    const shape = shapeOf(node);
    if (shape.kind === "nullable") node = shape.inner;
    if (shape.kind === "list") node = shape.item;
    const properties = (node.properties ?? {}) as Record<string, JsonSchema>;
    node = properties[name] ?? node;
  }
  return node;
}

describe("resolve", () => {
  it("follows a reference to a definition", () => {
    const cost = resolve(skills, { $ref: "#/$defs/Cost" });
    expect(cost.title).toBe("Cost");
  });

  it("keeps the words written next to the reference", () => {
    const area = skills.properties?.area as JsonSchema;
    const resolved = resolve(skills, area);
    expect(resolved.title).toBe("AreaDef");
    expect(resolved.description).toBe(area.description);
  });

  it("gives a node without a reference as it is", () => {
    const node = { type: "string" };
    expect(resolve(skills, node)).toBe(node);
  });
});

describe("link", () => {
  it("replaces references by the definitions, recursive ones included", () => {
    const entry = at(linked, "effects") as JsonSchema;
    expect(entry.items?.title).toBe("SkillEffectEntry");
    const condition = at(linked, "effects", "if");
    const shape = shapeOf(condition);
    if (shape.kind !== "nullable") throw new Error("not nullable");
    const union = shapeOf(shape.inner);
    if (union.kind !== "union") throw new Error("not a union");
    const all = shapeOf(union.members[0]);
    if (all.kind !== "object") throw new Error("not an object");
    const inner = shapeOf(all.properties.all);
    if (inner.kind !== "list") throw new Error("not a list");
    expect(inner.item.oneOf?.[0]).toBe(union.members[0]);
  });
});

describe("link, again", () => {
  it("gives a linked schema, and any node of one, back as it is", () => {
    expect(link(skills)).toBe(linked);
    expect(link(linked)).toBe(linked);
    const entry = shapeOf(at(linked, "effects"));
    if (entry.kind !== "list") throw new Error("not a list");
    expect(link(entry.item)).toBe(entry.item);
    // The node `describe` makes of a wrapped one is a copy, and is linked too.
    const condition = shapeOf(at(linked, "effects", "if"));
    if (condition.kind !== "nullable") throw new Error("not nullable");
    expect(link(condition.inner)).toBe(condition.inner);
  });
});

describe("definitionOf", () => {
  const root: JsonSchema = {
    $defs: { Thing: { type: "object", title: "Thing", properties: {} } },
    type: "object",
    properties: {
      plain: { $ref: "#/$defs/Thing", description: "Said by the property." },
      titled: { $ref: "#/$defs/Thing", title: "Mine" },
      maybe: { anyOf: [{ $ref: "#/$defs/Thing" }, { type: "null" }] },
      inline: { type: "object", title: "Thing", properties: {} },
    },
  };
  const properties = link(root).properties as Record<string, JsonSchema>;

  it("names the definition a node was linked from", () => {
    expect(definitionOf(properties.plain)).toBe("Thing");
    expect(definitionOf(properties.maybe.anyOf?.[0] as JsonSchema)).toBe(
      "Thing",
    );
  });

  it("survives a title the property writes over the definition's", () => {
    expect(properties.titled.title).toBe("Mine");
    expect(definitionOf(properties.titled)).toBe("Thing");
  });

  it("survives what describe does to a wrapped node", () => {
    const shape = shapeOf({ ...properties.maybe, title: "Wrapper" });
    if (shape.kind !== "nullable") throw new Error("not nullable");
    expect(shape.inner.title).toBe("Wrapper");
    expect(definitionOf(shape.inner)).toBe("Thing");
  });

  it("is undefined for a node that was never a definition", () => {
    expect(definitionOf(properties.inline)).toBeUndefined();
  });
});

describe("describe", () => {
  it("classifies the scalars", () => {
    expect(shapeOf(at(linked, "name"))).toEqual({
      kind: "text",
    });
    expect(shapeOf(at(linked, "free"))).toEqual({ kind: "boolean" });
    expect(shapeOf(at(linked, "max_distance"))).toMatchObject({
      kind: "integer",
      unit: "cells",
    });
    expect(shapeOf(at(linked, "format"))).toEqual({
      kind: "constant",
      value: 2,
    });
  });

  it("classifies an enum as a choice", () => {
    const area = at(linked, "area");
    const shape = shapeOf(area);
    if (shape.kind !== "object") throw new Error("not an object");
    expect(shapeOf(shape.properties.shape)).toEqual({
      kind: "choice",
      options: ["point", "ball", "cross", "all"],
    });
  });

  it("classifies the ids as references and lists of references", () => {
    expect(shapeOf(at(linked, "costs", "resource"))).toEqual({
      kind: "reference",
      refersTo: "resources",
    });
    const unit = kindSchemas.units;
    expect(shapeOf(at(link(unit), "skills"))).toEqual({
      kind: "reference-list",
      refersTo: "skills",
    });
  });

  it("gives the annotations of a nullable to what it wraps", () => {
    const scenario = link(kindSchemas.scenarios);
    const skillsOfUnit = at(scenario, "units", "skills");
    const shape = shapeOf(skillsOfUnit);
    if (shape.kind !== "nullable") throw new Error("not nullable");
    expect(shapeOf(shape.inner)).toEqual({
      kind: "reference-list",
      refersTo: "skills",
    });
    const turns = shapeOf(at(linked, "effects", "effect"));
    expect(turns.kind).toBe("union");
  });

  it("classifies a nullable number with its unit", () => {
    const entry = shapeOf(at(linked, "effects"));
    if (entry.kind !== "list") throw new Error("not a list");
    const effect = shapeOf(entry.item);
    if (effect.kind !== "object") throw new Error("not an object");
    const union = shapeOf(effect.properties.effect);
    if (union.kind !== "union") throw new Error("not a union");
    const apply = union.members.find((m) => m.title === "ApplyStatusEffect");
    const turns = shapeOf(
      (apply?.properties as Record<string, JsonSchema>).turns,
    );
    if (turns.kind !== "nullable") throw new Error("not nullable");
    expect(shapeOf(turns.inner)).toMatchObject({
      kind: "integer",
      unit: "turns",
      minimum: 1,
    });
  });

  it("classifies a cell as a tuple and a list of cells as a list", () => {
    const scenario = link(kindSchemas.scenarios);
    const board = shapeOf(at(scenario, "board"));
    if (board.kind !== "nullable") throw new Error("not nullable");
    const object = shapeOf(board.inner);
    if (object.kind !== "object") throw new Error("not an object");
    const obstacles = shapeOf(object.properties.obstacles);
    if (obstacles.kind !== "list") throw new Error("not a list");
    expect(shapeOf(obstacles.item).kind).toBe("tuple");
  });

  it("reads a map of resistances as keys of elements and values in percent", () => {
    const stats = shapeOf(at(link(kindSchemas.units), "stats"));
    if (stats.kind !== "object") throw new Error("not an object");
    const resistances = shapeOf(stats.properties.resistances);
    expect(resistances).toMatchObject({ kind: "map", refersTo: "elements" });
    if (resistances.kind !== "map") throw new Error("not a map");
    expect(shapeOf(resistances.value)).toMatchObject({
      kind: "integer",
      unit: "percent",
    });
  });

  it("classifies a free map of numbers as a map without references", () => {
    const variables = shapeOf(at(link(kindSchemas.scenarios), "variables"));
    expect(variables).toMatchObject({ kind: "map" });
    expect((variables as { refersTo?: string }).refersTo).toBeUndefined();
  });

  it("says unsupported for what it does not know", () => {
    expect(shapeOf({ type: "number" }).kind).toBe("unsupported");
    expect(
      shapeOf({ anyOf: [{ type: "string" }, { type: "integer" }] }).kind,
    ).toBe("unsupported");
  });
});

describe("variantOf", () => {
  const entry = shapeOf(at(linked, "effects"));
  if (entry.kind !== "list") throw new Error("not a list");
  const entryShape = shapeOf(entry.item);
  if (entryShape.kind !== "object") throw new Error("not an object");
  const effects = shapeOf(entryShape.properties.effect);
  if (effects.kind !== "union") throw new Error("not a union");
  const conditionShape = shapeOf(entryShape.properties.if);
  if (conditionShape.kind !== "nullable") throw new Error("not nullable");
  const conditions = shapeOf(conditionShape.inner);
  if (conditions.kind !== "union") throw new Error("not a union");

  it("finds an effect by its type", () => {
    const index = variantOf(entryShape.properties.effect, {
      type: "apply_status",
    });
    expect(effects.members[index as number].title).toBe("ApplyStatusEffect");
  });

  it("finds a quantity by its quantity", () => {
    const compare = conditions.members.find((m) => m.title === "CompareCond");
    const quantities = shapeOf(
      (compare?.properties as Record<string, JsonSchema>).compare,
    );
    if (quantities.kind !== "union") throw new Error("not a union");
    const index = variantOf(
      (compare?.properties as Record<string, JsonSchema>).compare,
      { quantity: "resource", of: "bearer", resource: "ap" },
    );
    expect(quantities.members[index as number].title).toBe("ResourceQ");
  });

  it("finds a condition by the key only it has", () => {
    const title = (value: unknown) =>
      conditions.members[variantOf(conditionShape.inner, value) as number]
        .title;
    expect(title({ all: [] })).toBe("AllCond");
    expect(title({ not: { all: [] } })).toBe("NotCond");
    expect(title({ has_status: "poison", of: "bearer" })).toBe("HasStatusCond");
    expect(title({ unit_state: "ko", of: "bearer" })).toBe("UnitStateCond");
    expect(title({ compare: { quantity: "hp", of: "bearer" } })).toBe(
      "CompareCond",
    );
  });

  it("says null for a value that is none of the members", () => {
    expect(variantOf(entryShape.properties.effect, {})).toBeNull();
    expect(variantOf(entryShape.properties.effect, null)).toBeNull();
    expect(
      variantOf(entryShape.properties.effect, { type: "nope" }),
    ).toBeNull();
  });
});

describe("blank", () => {
  it("is a new effect entry with its required fields", () => {
    const entry = shapeOf(at(linked, "effects"));
    if (entry.kind !== "list") throw new Error("not a list");
    expect(blank(entry.item)).toEqual({ effect: { type: "damage" } });
  });

  it("gives the empty value of each shape", () => {
    expect(blank({ type: "string" })).toBe("");
    expect(blank({ type: "integer", minimum: 1 })).toBe(1);
    expect(blank({ type: "integer" })).toBe(0);
    expect(blank({ type: "boolean" })).toBe(false);
    expect(blank({ enum: ["a", "b"], type: "string" })).toBe("a");
    expect(blank({ type: "array", items: { type: "string" } })).toEqual([]);
    expect(
      blank({
        type: "array",
        prefixItems: [{ type: "integer" }, { type: "integer" }],
      }),
    ).toEqual([0, 0]);
    expect(
      blank({ anyOf: [{ type: "integer" }, { type: "null" }] }),
    ).toBeNull();
    expect(
      blank({
        type: "object",
        patternProperties: { "^a$": { type: "integer" } },
      }),
    ).toEqual({});
  });
});
