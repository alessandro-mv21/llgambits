import type { Component } from "svelte";
import type { FieldShape } from "../schema";
import BooleanControl from "./BooleanControl.svelte";
import ChoiceControl from "./ChoiceControl.svelte";
import ConstantControl from "./ConstantControl.svelte";
import IntegerControl from "./IntegerControl.svelte";
import ListControl from "./ListControl.svelte";
import MapControl from "./MapControl.svelte";
import NullableControl from "./NullableControl.svelte";
import ObjectControl from "./ObjectControl.svelte";
import ReferenceControl from "./ReferenceControl.svelte";
import ReferenceListControl from "./ReferenceListControl.svelte";
import TextControl from "./TextControl.svelte";
import TupleControl from "./TupleControl.svelte";
import type { ControlProps } from "./types";
import UnionControl from "./UnionControl.svelte";
import UnsupportedControl from "./UnsupportedControl.svelte";

/** The control that edits each shape of node. */
export const CONTROLS: {
  [K in FieldShape["kind"]]: Component<ControlProps<K>>;
} = {
  text: TextControl,
  integer: IntegerControl,
  boolean: BooleanControl,
  choice: ChoiceControl,
  reference: ReferenceControl,
  "reference-list": ReferenceListControl,
  tuple: TupleControl,
  map: MapControl,
  object: ObjectControl,
  list: ListControl,
  union: UnionControl,
  nullable: NullableControl,
  constant: ConstantControl,
  unsupported: UnsupportedControl,
};
