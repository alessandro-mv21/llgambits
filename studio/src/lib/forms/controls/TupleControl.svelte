<script lang="ts">
  import Node from "../Node.svelte";
  import { set } from "../paths";
  import type { ControlProps } from "./types";

  let { shape, value, onchange, path, label }: ControlProps<"tuple"> = $props();

  // Every tuple of the content schemas is a cell.
  const names = $derived(
    shape.items.length === 2
      ? ["x", "y"]
      : shape.items.map((_, i) => String(i + 1)),
  );
  const items = $derived(Array.isArray(value) ? value : []);
</script>

<div class="tuple">
  {#each shape.items as item, i (i)}
    <Node
      node={item}
      value={items[i]}
      onchange={(next) => {
        if (next !== undefined) onchange(set(items, [i], next));
      }}
      path={[...path, i]}
      label="{label} {names[i]}"
    />
  {/each}
</div>

<style>
  .tuple {
    display: flex;
    gap: var(--space-3);
  }
</style>
