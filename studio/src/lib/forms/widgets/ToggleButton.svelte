<script lang="ts">
  import Check from "@lucide/svelte/icons/check";
  import type { Snippet } from "svelte";

  interface Props {
    pressed: boolean;
    onclick: () => void;
    children: Snippet;
  }

  let { pressed, onclick, children }: Props = $props();
</script>

<!-- The check says it as well as the colour, so that the state is not told by colour alone. -->
<button type="button" class="toggle" aria-pressed={pressed} {onclick}>
  {#if pressed}<Check size={14} aria-hidden="true" />{/if}
  {@render children()}
</button>

<style>
  .toggle {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    min-height: 32px;
    padding: var(--space-1) var(--space-3);
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
    cursor: pointer;
  }
  .toggle:hover {
    border-color: var(--ink-muted);
  }
  .toggle[aria-pressed="true"] {
    font-weight: 600;
    background: var(--sunken);
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
  }
</style>
