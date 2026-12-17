<script lang="ts">
  import type { Component } from "svelte";
  import { CONTROLS } from "./controls/registry";
  import type { ControlProps } from "./controls/types";
  import { describe } from "./schema";
  import { widgetFor } from "./widgets/registry";

  /**
   * Edits a node with the widget written for it if there is one, else with the
   * control its shape asks for, without a frame.
   */
  let props: Omit<ControlProps, "shape"> = $props();

  const shape = $derived(describe(props.node));
  const Edit = $derived(
    widgetFor(props.node) ?? (CONTROLS[shape.kind] as Component<ControlProps>),
  );
</script>

<Edit {...props} {shape} />
