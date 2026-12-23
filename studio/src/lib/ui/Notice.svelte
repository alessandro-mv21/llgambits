<script lang="ts">
  import type { Snippet } from "svelte";

  interface Props {
    tone?: "info" | "danger" | "positive";
    /** Lays the children in a row that wraps, for a message with its buttons. */
    inline?: boolean;
    /**
     * False when an enclosing live region already announces the notice, so
     * that a screen reader does not read it twice.
     */
    announce?: boolean;
    children: Snippet;
  }

  let {
    tone = "info",
    inline = false,
    announce = true,
    children,
  }: Props = $props();
</script>

<!-- Errors interrupt the reader; the other tones wait politely. -->
<div
  class="notice {tone}"
  class:inline
  role={!announce ? undefined : tone === "danger" ? "alert" : "status"}
>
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
  .inline {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2) var(--space-3);
    align-items: center;
  }
  .inline :global(p) {
    margin: 0;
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
