<script lang="ts">
  import ArrowDown from "@lucide/svelte/icons/arrow-down";
  import ArrowUp from "@lucide/svelte/icons/arrow-up";
  import Plus from "@lucide/svelte/icons/plus";
  import Trash2 from "@lucide/svelte/icons/trash-2";
  import Button from "../../ui/Button.svelte";
  import IconButton from "../../ui/IconButton.svelte";
  import Node from "../Node.svelte";
  import { move, remove, set } from "../paths";
  import { blank } from "../schema";
  import type { ControlProps } from "./types";

  let { shape, value, onchange, path, label }: ControlProps<"list"> = $props();

  const items = $derived(Array.isArray(value) ? value : []);
</script>

<div class="list">
  {#each items as item, i (i)}
    <div class="item">
      <Node
        node={shape.item}
        value={item}
        onchange={(next) => {
          if (next !== undefined) onchange(set(items, [i], next));
        }}
        path={[...path, i]}
        label="{label} {i + 1}"
      >
        {#snippet actions()}
          <IconButton
            icon={ArrowUp}
            label="Move {label} {i + 1} up"
            disabled={i === 0}
            disabledReason="It is the first."
            onclick={() => onchange(move(items, [], i, i - 1))}
          />
          <IconButton
            icon={ArrowDown}
            label="Move {label} {i + 1} down"
            disabled={i === items.length - 1}
            disabledReason="It is the last."
            onclick={() => onchange(move(items, [], i, i + 1))}
          />
          <IconButton
            icon={Trash2}
            label="Remove {label} {i + 1}"
            onclick={() => onchange(remove(items, [i]))}
          />
        {/snippet}
      </Node>
    </div>
  {/each}
  <div>
    <Button
      variant="quiet"
      aria-label="Add to {label}"
      onclick={() => onchange([...items, blank(shape.item)])}
    >
      <Plus size={16} aria-hidden="true" />Add
    </Button>
  </div>
</div>

<style>
  .list {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .item {
    padding-left: var(--space-3);
    border-left: var(--rule-width) solid var(--border);
  }
</style>
