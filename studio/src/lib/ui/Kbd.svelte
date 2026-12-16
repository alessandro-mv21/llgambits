<script lang="ts">
  import type { Snippet } from "svelte";

  let { children }: { children: Snippet } = $props();
</script>

<kbd>{@render children()}</kbd>

<style>
  kbd {
    display: inline-block;
    padding: 0 var(--space-1);
    font-size: var(--text-xs);
    background: var(--sunken);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-sm);
  }
</style>
