<script lang="ts">
  import Button from "../../ui/Button.svelte";
  import Control from "../Control.svelte";
  import { blank, describe, isScalar } from "../schema";
  import type { ControlProps } from "./types";

  let {
    shape,
    value,
    onchange,
    path,
    label,
    id,
    describedby,
    invalid,
  }: ControlProps<"nullable"> = $props();

  // A text, a number or a choice is shown empty while it is null; the rest is
  // not shown until it is set, since there is nothing to fill in.
  const empty = $derived(isScalar(describe(shape.inner)));
</script>

{#if empty || (value !== null && value !== undefined)}
  <Control
    node={shape.inner}
    {value}
    onchange={(next) =>
      onchange(next === undefined || next === "" ? null : next)}
    {path}
    {label}
    {id}
    {describedby}
    {invalid}
  />
{:else}
  <div class="unset">
    <span>Not set</span>
    <Button
      aria-label="Set {label}"
      onclick={() => onchange(blank(shape.inner))}
    >
      Set
    </Button>
  </div>
{/if}

<style>
  .unset {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
