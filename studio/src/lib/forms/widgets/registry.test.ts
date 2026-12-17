import { describe, expect, it } from "vitest";
import { eventFilters, kindSchemas } from "../../content/schemas";
import {
  definitionOf,
  describe as shapeOf,
  link,
  type JsonSchema,
} from "../schema";
import { groupEvents } from "./events";
import { groupsOf, widgetFor } from "./registry";
import ConditionBuilder from "./ConditionBuilder.svelte";
import TriggerPicker from "./TriggerPicker.svelte";
import AreaReach from "./AreaReach.svelte";
import Recipients from "./Recipients.svelte";

const statuses = link(kindSchemas.statuses);
const skills = link(kindSchemas.skills);

function property(node: JsonSchema, name: string): JsonSchema {
  const shape = shapeOf(node);
  if (shape.kind !== "object") throw new Error("not an object");
  return shape.properties[name];
}

function itemOf(node: JsonSchema): JsonSchema {
  const shape = shapeOf(node);
  if (shape.kind !== "list") throw new Error("not a list");
  return shape.item;
}

function innerOf(node: JsonSchema): JsonSchema {
  const shape = shapeOf(node);
  if (shape.kind !== "nullable") throw new Error("not nullable");
  return shape.inner;
}

const reaction = itemOf(property(statuses, "reactions"));
const skillEntry = itemOf(property(skills, "effects"));
const reactionEntry = itemOf(property(reaction, "effects"));

describe("widgetFor", () => {
  it("picks the trigger picker for a trigger, whatever its property says", () => {
    expect(widgetFor(property(reaction, "trigger"))).toBe(TriggerPicker);
    const titled = { ...property(reaction, "trigger"), title: "Listens to" };
    expect(widgetFor(titled)).toBe(TriggerPicker);
  });

  it("picks the condition builder for every union of conditions", () => {
    const condition = innerOf(property(reaction, "condition"));
    expect(widgetFor(condition)).toBe(ConditionBuilder);
    expect(widgetFor(innerOf(property(skillEntry, "if")))).toBe(
      ConditionBuilder,
    );
    const all = condition.oneOf?.[0] as JsonSchema;
    expect(widgetFor(itemOf(property(all, "all")))).toBe(ConditionBuilder);
    expect(widgetFor(property(condition.oneOf?.[2] as JsonSchema, "not"))).toBe(
      ConditionBuilder,
    );
  });

  it("leaves the other unions and objects to the generic controls", () => {
    const condition = innerOf(property(reaction, "condition"));
    const compare = condition.oneOf?.[3] as JsonSchema;
    expect(widgetFor(property(skillEntry, "effect"))).toBeUndefined();
    expect(widgetFor(property(compare, "compare"))).toBeUndefined();
    expect(widgetFor(reaction)).toBeUndefined();
    expect(widgetFor(skillEntry)).toBeUndefined();
    expect(widgetFor(condition.oneOf?.[3] as JsonSchema)).toBeUndefined();
  });

  it("does not take a look-alike for a trigger or a union of conditions", () => {
    const trigger = property(reaction, "trigger");
    const inline = JSON.parse(JSON.stringify(trigger)) as JsonSchema;
    expect(definitionOf(inline)).toBeUndefined();
    expect(widgetFor(inline)).toBeUndefined();
    const members = (
      innerOf(property(reaction, "condition")).oneOf ?? []
    ).slice(3);
    expect(widgetFor({ oneOf: members })).toBeUndefined();
  });
});

describe("groupsOf", () => {
  it("groups the recipients of a skill's effect entry", () => {
    const groups = groupsOf(
      (skillEntry as Required<Pick<JsonSchema, "properties">>).properties,
    );
    expect(groups.map((g) => g.component)).toEqual([Recipients]);
    expect(groups[0].fields).toEqual(["to", "sides", "alive"]);
  });

  it("groups the reach and the area of a skill", () => {
    const groups = groupsOf(
      (skills as Required<Pick<JsonSchema, "properties">>).properties,
    );
    expect(groups.map((g) => g.component)).toEqual([AreaReach]);
    expect(groups[0].fields).toEqual([
      "max_distance",
      "vertical_range",
      "area",
    ]);
  });

  it("does not group the fields of a reaction's effect entry, which has only `to`", () => {
    const properties = (
      reactionEntry as Required<Pick<JsonSchema, "properties">>
    ).properties;
    expect(Object.keys(properties)).toContain("to");
    expect(groupsOf(properties)).toEqual([]);
  });

  it("is found only in the objects it is meant for, in every kind", () => {
    const where: Record<string, Set<string>> = {};
    const seen = new Set<JsonSchema>();
    const visit = (node: JsonSchema): void => {
      if (seen.has(node)) return;
      seen.add(node);
      const shape = shapeOf(node);
      if (shape.kind === "object") {
        for (const group of groupsOf(shape.properties)) {
          (where[group.fields[0]] ??= new Set()).add(node.title ?? "?");
        }
        Object.values(shape.properties).forEach(visit);
      } else if (shape.kind === "list") visit(shape.item);
      else if (shape.kind === "nullable") visit(shape.inner);
      else if (shape.kind === "union") shape.members.forEach(visit);
      else if (shape.kind === "map") visit(shape.value);
    };
    Object.values(kindSchemas).forEach((schema) => visit(link(schema)));
    expect(
      Object.fromEntries(Object.entries(where).map(([k, v]) => [k, [...v]])),
    ).toEqual({
      to: ["SkillEffectEntry"],
      max_distance: ["SkillDef"],
    });
  });
});

describe("groupEvents", () => {
  const events = shapeOf(property(property(reaction, "trigger"), "event"));

  it("places every event the schema allows, and `any` apart", () => {
    if (events.kind !== "choice") throw new Error("not a choice");
    const { any, groups } = groupEvents(events.options);
    expect(any?.label).toBe("Any event");
    expect(groups.map((g) => g.label)).toEqual([
      "Turns",
      "Skills",
      "Hits",
      "HP",
      "Statuses",
      "Zones",
      "Resources",
      "Battle",
    ]);
    const placed = [any, ...groups.flatMap((g) => g.options)].map(
      (o) => o?.event,
    );
    expect(placed.sort()).toEqual([...events.options].sort());
    expect(Object.keys(eventFilters).sort()).toEqual(
      [...events.options].sort(),
    );
  });

  it("keeps an event no group knows in a last group instead of losing it", () => {
    const { groups } = groupEvents(["damage", "brand_new"]);
    expect(groups.map((g) => [g.label, g.options.map((o) => o.event)])).toEqual(
      [
        ["Hits", ["damage"]],
        ["Other", ["brand_new"]],
      ],
    );
  });
});
