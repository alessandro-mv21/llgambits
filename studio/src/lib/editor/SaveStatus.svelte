<script lang="ts">
  import Button from "../ui/Button.svelte";
  import type { SaveTracking } from "./document.svelte";

  interface Props {
    /** The editor whose edits are on their way to the file. */
    editor: SaveTracking;
  }

  let { editor }: Props = $props();

  const failed = $derived(
    editor.saveState === "error" || editor.saveState === "conflict",
  );
  const status = $derived(
    editor.saveState === "saved"
      ? "Saved"
      : failed
        ? `Not saved: ${editor.saveError ?? "something went wrong"}`
        : "Saving…",
  );
</script>

<p class="status" class:failed role="status">{status}</p>
{#if editor.saveState === "error"}
  <Button variant="quiet" onclick={() => void editor.flush()}>Try again</Button>
{/if}

<style>
  .status {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .failed {
    color: var(--danger);
  }
</style>
