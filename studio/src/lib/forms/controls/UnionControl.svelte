<script lang="ts">
  import Control from "../Control.svelte";
  import { blank, variantLabel, variantOf } from "../schema";
  import OptionSelect from "./OptionSelect.svelte";
  import type { ControlProps } from "./types";

  let {
    node,
    shape,
    value,
    onchange,
    path,
    label,
    id,
    describedby,
    invalid,
  }: ControlProps<"union"> = $props();

  const index = $derived(variantOf(node, value));
</script>

<div class="union">
  <OptionSelect
    {id}
    value={index === null ? undefined : String(index)}
    options={shape.members.map((_, i) => ({
      value: String(i),
      label: variantLabel(node, i),
    }))}
    placeholder="Choose a type…"
    label="{label} type"
    {describedby}
    {invalid}
    onchange={(chosen) => onchange(blank(shape.members[Number(chosen)]))}
  />
  {#if index !== null}
    <Control
      node={shape.members[index]}
      {value}
      {onchange}
      {path}
      {label}
      id="{id}-variant"
    />
  {/if}
</div>

<style>
  .union {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
</style>
