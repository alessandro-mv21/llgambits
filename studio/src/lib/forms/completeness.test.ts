import { describe, expect, it } from "vitest";
import { kindSchemas } from "../content/schemas";
import { CONTROLS } from "./controls/registry";
import {
  describe as shapeOf,
  link,
  type FieldShape,
  type JsonSchema,
} from "./schema";

type Found = [where: string, node: JsonSchema];

/** Every node a form can meet while editing a kind, with where it is. */
function walk(
  node: JsonSchema,
  where: string,
  seen: Set<JsonSchema>,
  into: Found[],
): void {
  if (seen.has(node)) return;
  seen.add(node);
  into.push([where, node]);
  const shape = shapeOf(node);
  const children: Found[] = [];
  switch (shape.kind) {
    case "object":
      children.push(...Object.entries(shape.properties));
      break;
    case "list":
      children.push(["items", shape.item]);
      break;
    case "tuple":
      children.push(...shape.items.map((item, i): Found => [`${i}`, item]));
      break;
    case "map":
      children.push(["values", shape.value]);
      break;
    case "nullable":
      children.push(["inner", shape.inner]);
      break;
    case "union":
      children.push(...shape.members.map((m, i): Found => [`${i}`, m]));
      break;
  }
  for (const [name, child] of children) {
    walk(child, `${where}.${name}`, seen, into);
  }
}

describe("every field of every kind of content", () => {
  const found: Found[] = [];
  for (const [kind, schema] of Object.entries(kindSchemas)) {
    walk(link(schema), kind, new Set(), found);
  }
  const shapes = found.map(([where, node]): [string, FieldShape] => [
    where,
    shapeOf(node),
  ]);

  it("has a shape a form understands", () => {
    expect(shapes.length).toBeGreaterThan(500);
    const unsupported = shapes.filter(([, s]) => s.kind === "unsupported");
    expect(unsupported.map(([where]) => where)).toEqual([]);
  });

  it("has a control for each shape", () => {
    for (const [where, shape] of shapes) {
      expect(CONTROLS[shape.kind], where).toBeTypeOf("function");
    }
  });

  it("leaves no control without a use", () => {
    const used = new Set(shapes.map(([, shape]) => shape.kind));
    const idle = Object.keys(CONTROLS).filter(
      (kind) => !used.has(kind as FieldShape["kind"]),
    );
    expect(idle).toEqual(["unsupported"]);
  });
});
