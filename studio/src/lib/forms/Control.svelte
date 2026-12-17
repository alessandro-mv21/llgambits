<script lang="ts">
  import type { Component } from "svelte";
  import { CONTROLS } from "./controls/registry";
  import type { ControlProps } from "./controls/types";
  import { describe } from "./schema";

  /** Edits a node with the control its shape asks for, without a frame. */
  let props: Omit<ControlProps, "shape"> = $props();

  const shape = $derived(describe(props.node));
  const Edit = $derived(CONTROLS[shape.kind] as Component<ControlProps>);
</script>

<Edit {...props} {shape} />
