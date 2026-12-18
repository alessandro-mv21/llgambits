<script lang="ts">
  import type { ApiError } from "../api/client";
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";

  interface Props {
    error: ApiError;
    /** Shows a Retry button that calls this. */
    onretry?: () => void;
    /** Shows a Dismiss button that calls this. */
    ondismiss?: () => void;
  }

  let { error, onretry, ondismiss }: Props = $props();
</script>

<Notice tone="danger">
  <p>{error.message}</p>
  {#if error.path}<p class="path">{error.path}</p>{/if}
  {#if error.details}
    <details>
      <summary>Details</summary>
      <pre>{error.details}</pre>
    </details>
  {/if}
  {#if onretry}<Button onclick={onretry}>Retry</Button>{/if}
  {#if ondismiss}<Button onclick={ondismiss}>Dismiss</Button>{/if}
</Notice>

<style>
  p {
    margin: 0 0 var(--space-2);
  }
  p:last-child {
    margin-bottom: 0;
  }
  .path {
    font-family: var(--font-mono);
    font-size: var(--text-xs);
    color: var(--ink-muted);
    overflow-wrap: anywhere;
  }
  details {
    margin-bottom: var(--space-2);
  }
  summary {
    cursor: pointer;
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  pre {
    margin: var(--space-1) 0 0;
    padding: var(--space-2);
    overflow: auto;
    font-size: var(--text-xs);
    background: var(--sunken);
    border-radius: var(--radius-sm);
  }
</style>
