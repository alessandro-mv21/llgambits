<script lang="ts">
  import Node from "../Node.svelte";
  import { set } from "../paths";
  import { humanize } from "../schema";
  import type { ControlProps } from "./types";

  interface Props extends ControlProps<"object"> {
    /** Names of properties to leave out, for the whole definition. */
    hidden?: readonly string[];
  }

  let { shape, value, onchange, path, hidden = [] }: Props = $props();

  const fields = $derived(
    Object.entries(shape.properties).filter(([name]) => !hidden.includes(name)),
  );
  const object = $derived(
    typeof value === "object" && value !== null ? value : {},
  );
</script>

<div class="object">
  {#each fields as [name, child] (name)}
    <Node
      node={child}
      value={(object as Record<string, unknown>)[name]}
      onchange={(next) => onchange(set(object, [name], next))}
      path={[...path, name]}
      label={humanize(name)}
    />
  {/each}
</div>

<style>
  .object {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
</style>
