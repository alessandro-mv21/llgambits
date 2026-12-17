<script lang="ts">
  import Node from "../Node.svelte";
  import { set } from "../paths";
  import { humanize, type JsonSchema } from "../schema";
  import { groupsOf, type Group } from "../widgets/registry";
  import type { ControlProps } from "./types";

  interface Props extends ControlProps<"object"> {
    /** Names of properties to leave out, for the whole definition. */
    hidden?: readonly string[];
  }

  let { node, shape, value, onchange, path, hidden = [] }: Props = $props();

  const object = $derived(
    typeof value === "object" && value !== null
      ? (value as Record<string, unknown>)
      : {},
  );
  // A widget for a group of fields takes the place of the first of them and
  // the others are left out, unless one of them is hidden.
  const groups = $derived(
    groupsOf(shape.properties).filter((group) =>
      group.fields.every((name) => !hidden.includes(name)),
    ),
  );
  const parts = $derived(
    Object.entries(shape.properties).flatMap(
      ([name, child]): { name: string; child: JsonSchema; group?: Group }[] => {
        if (hidden.includes(name)) return [];
        const group = groups.find((g) => g.fields.includes(name));
        if (group === undefined) return [{ name, child }];
        return name === group.fields[0] ? [{ name, child, group }] : [];
      },
    ),
  );
</script>

<div class="object">
  {#each parts as { name, child, group } (name)}
    {#if group}
      {@const Widget = group.component}
      <Widget {node} {shape} value={object} {onchange} {path} />
    {:else}
      <Node
        node={child}
        value={object[name]}
        onchange={(next) => onchange(set(object, [name], next))}
        path={[...path, name]}
        label={humanize(name)}
      />
    {/if}
  {/each}
</div>

<style>
  .object {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
</style>
