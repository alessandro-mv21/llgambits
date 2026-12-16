<script lang="ts">
  import type { Snippet } from "svelte";

  interface Props {
    tone?: "neutral" | "accent" | "info" | "danger" | "positive";
    children: Snippet;
  }

  let { tone = "neutral", children }: Props = $props();
</script>

<span class="badge {tone}">{@render children()}</span>

<style>
  .badge {
    display: inline-block;
    padding: 0 var(--space-2);
    font-size: var(--text-xs);
    line-height: 1.5;
    color: var(--ink-muted);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-sm);
  }
  .accent {
    color: var(--accent);
    border-color: var(--accent);
  }
  .info {
    color: var(--info);
    border-color: var(--info);
  }
  .danger {
    color: var(--danger);
    border-color: var(--danger);
  }
  .positive {
    color: var(--positive);
    border-color: var(--positive);
  }
</style>
