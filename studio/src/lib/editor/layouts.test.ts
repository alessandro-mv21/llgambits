import { describe, expect, it } from "vitest";
import { kindSchemas } from "../content/schemas";
import { describe as shapeOf, link } from "../forms/schema";
import { KINDS } from "../kinds";
import { entryOfField, hiddenInHeader, LAYOUTS } from "./layouts";

/** What the schema of a kind says its top-level fields are. */
function fieldsOf(kind: string) {
  const root = shapeOf(link(kindSchemas[kind]));
  if (root.kind !== "object") throw new Error(`${kind} is not an object`);
  const lists: string[] = [];
  const chips: string[] = [];
  for (const [name, node] of Object.entries(root.properties)) {
    const shape = shapeOf(node);
    if (shape.kind === "list" && shapeOf(shape.item).kind === "object") {
      lists.push(name);
    } else if (shape.kind === "reference-list" || shape.kind === "map") {
      chips.push(name);
    }
  }
  return { lists, chips };
}

describe("LAYOUTS", () => {
  it("has a layout for every kind", () => {
    expect(Object.keys(LAYOUTS).sort()).toEqual([...KINDS].sort());
  });

  // The server describes entry by entry the top-level lists of objects
  // (`ENTRY_LISTS`, src/engine/content/sentences.py); the schemas tell the
  // same lists, so the table cannot drift from the engine unnoticed.
  it.each(KINDS)("%s lists the lists of objects its schema has", (kind) => {
    const { lists, chips } = fieldsOf(kind);
    expect(LAYOUTS[kind].lists.map((list) => list.field).sort()).toEqual(
      lists.sort(),
    );
    expect([...LAYOUTS[kind].chips].sort()).toEqual([...chips].sort());
  });

  it("names the entries of every list in the singular", () => {
    expect(LAYOUTS.skills.lists).toEqual([
      expect.objectContaining({ field: "effects", singular: "effect" }),
      expect.objectContaining({ field: "costs", singular: "cost" }),
    ]);
  });
});

describe("hiddenInHeader", () => {
  it("leaves out the file's own keys and the lists shown in the centre", () => {
    expect(hiddenInHeader("skills")).toEqual([
      "format",
      "id",
      "effects",
      "costs",
    ]);
    expect(hiddenInHeader("elements")).toEqual(["format", "id"]);
    // Chips are edited in the form.
    expect(hiddenInHeader("units")).not.toContain("skills");
  });

  it("leaves out the board of a scenario, which the centre shows", () => {
    expect(hiddenInHeader("scenarios")).toContain("board");
    expect(hiddenInHeader("skills")).not.toContain("board");
  });
});

describe("entryOfField", () => {
  it("finds the entry a field of a problem belongs to", () => {
    expect(entryOfField("skills", "effects[1].effect.power")).toEqual({
      list: "effects",
      index: 1,
      path: "effects[1]",
      rest: "effect.power",
    });
    expect(entryOfField("skills", "effects[0]")).toEqual({
      list: "effects",
      index: 0,
      path: "effects[0]",
      rest: "",
    });
  });

  it("gives none for a field of the definition itself", () => {
    expect(entryOfField("skills", "name")).toBeNull();
    expect(entryOfField("skills", "")).toBeNull();
    expect(entryOfField("skills", "effects")).toBeNull();
    expect(entryOfField("units", "skills[0]")).toBeNull();
  });
});
