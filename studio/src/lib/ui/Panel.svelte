<script lang="ts">
  import type { Snippet } from "svelte";

  interface Props {
    /** Small uppercase label in the header. */
    label: string;
    /** Content on the right of the header, such as actions. */
    actions?: Snippet;
    children: Snippet;
  }

  let { label, actions, children }: Props = $props();
</script>

<section class="panel">
  <header>
    <h2>{label}</h2>
    {#if actions}
      <div class="actions">{@render actions()}</div>
    {/if}
  </header>
  <div class="body">{@render children()}</div>
</section>

<style>
  .panel {
    background: var(--surface);
    border: var(--rule-width) solid var(--rule);
    border-radius: var(--radius-md);
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2);
    padding: var(--space-2) var(--space-3);
    border-bottom: var(--rule-width) solid var(--rule);
  }
  h2 {
    margin: 0;
    font-family: var(--font-sans);
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  .actions {
    display: flex;
    gap: var(--space-1);
  }
  .body {
    padding: var(--space-3);
  }
</style>
