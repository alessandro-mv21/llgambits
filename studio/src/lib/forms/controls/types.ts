import type { Path } from "../paths";
import type { FieldShape, JsonSchema } from "../schema";

/** What every control is given. */
export interface ControlProps<
  K extends FieldShape["kind"] = FieldShape["kind"],
> {
  /** The node the control edits, from a linked schema. */
  node: JsonSchema;
  /** What `describe` says of the node. */
  shape: Extract<FieldShape, { kind: K }>;
  /** What the file holds there; undefined if nothing. */
  value: unknown;
  /** Asks for another value; undefined asks for none (an empty field). */
  onchange: (value: unknown) => void;
  /** Where the value is in the definition, to find its problems. */
  path: Path;
  /** What the person sees as the name of the field. */
  label: string;
  /** The id of the element the label points to. */
  id: string;
  /** The ids of what describes the field (help, problems). */
  describedby?: string;
  /** Whether the engine has problems with the field. */
  invalid?: boolean;
}
