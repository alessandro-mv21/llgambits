<script lang="ts">
  import type { Snippet } from "svelte";

  interface Props {
    tone?: "info" | "danger" | "positive";
    children: Snippet;
  }

  let { tone = "info", children }: Props = $props();
</script>

<!-- Errors interrupt the reader; the other tones wait politely. -->
<div class="notice {tone}" role={tone === "danger" ? "alert" : "status"}>
  {@render children()}
</div>

<style>
  .notice {
    padding: var(--space-2) var(--space-3);
    font-size: var(--text-sm);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-left-width: 3px;
    border-radius: var(--radius-sm);
  }
  .info {
    border-left-color: var(--info);
  }
  .danger {
    border-left-color: var(--danger);
  }
  .positive {
    border-left-color: var(--positive);
  }
</style>
