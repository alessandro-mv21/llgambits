import type { Component } from "svelte";
import type { ControlProps } from "../controls/types";
import type { Path } from "../paths";
import { definitionOf, type FieldShape, type JsonSchema } from "../schema";
import AreaReach from "./AreaReach.svelte";
import ConditionBuilder from "./ConditionBuilder.svelte";
import Recipients from "./Recipients.svelte";
import TriggerPicker from "./TriggerPicker.svelte";

/**
 * Widgets: controls written for one structure of the content schemas, that
 * edit it better than the generic ones. Two kinds:
 *
 * - a widget for a whole node (`widgetFor`), which stands in for the generic
 *   control of the node: a trigger, a condition;
 * - a widget for a group of fields of an object (`groupsOf`), which edits
 *   those fields together and stands in for their generic controls: the
 *   recipients of an effect, the reach and area of a skill.
 *
 * Both are found when asked, not listed in a table, because the widgets are
 * made of the generic controls and these reach back to this file.
 */

/** What a widget for a group of fields of an object is given. */
export interface GroupProps {
  /** The object, from a linked schema. */
  node: JsonSchema;
  shape: Extract<FieldShape, { kind: "object" }>;
  /** What the file holds for the whole object; empty if nothing. */
  value: Record<string, unknown>;
  /** Asks for another value of the whole object. */
  onchange: (value: Record<string, unknown>) => void;
  /** Where the object is in the definition. */
  path: Path;
}

/** A widget for a group of fields of an object. */
export interface Group {
  /** The names of the fields it edits; it is used where the object has all of them. */
  fields: readonly string[];
  component: Component<GroupProps>;
}

/** Tells whether a node is a union of conditions: one that has `all` among its members. */
function isCondition(node: JsonSchema): boolean {
  return (node.oneOf ?? []).some(
    (member) => definitionOf(member) === "AllCond",
  );
}

/**
 * Finds the widget for a node.
 *
 * A trigger is the definition `TriggerDef`; a condition is a union with
 * `AllCond` among its members, wherever it is written (a property, the rows
 * of a group, a nullable). The definition is told by `definitionOf`, not by
 * the title, which a property can write over.
 *
 * Args:
 *   node: A node of a linked schema.
 *
 * Returns:
 *   The widget; undefined for a node the generic controls edit.
 */
export function widgetFor(
  node: JsonSchema,
): Component<ControlProps> | undefined {
  if (definitionOf(node) === "TriggerDef") {
    return TriggerPicker as unknown as Component<ControlProps>;
  }
  if (isCondition(node)) {
    return ConditionBuilder as unknown as Component<ControlProps>;
  }
  return undefined;
}

function groups(): Group[] {
  return [
    // `sides` and `alive` are of the effect entry of a skill; that of a
    // reaction has only `to`, which is a reference.
    { fields: ["to", "sides", "alive"], component: Recipients },
    {
      fields: ["max_distance", "vertical_range", "area"],
      component: AreaReach,
    },
  ];
}

/**
 * Finds the widgets for groups of fields of an object.
 *
 * Args:
 *   properties: The properties of an object of a linked schema.
 *
 * Returns:
 *   The groups whose fields the object has all of.
 */
export function groupsOf(properties: Record<string, JsonSchema>): Group[] {
  return groups().filter((group) =>
    group.fields.every((name) => name in properties),
  );
}
