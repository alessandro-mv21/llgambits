<script lang="ts">
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";
  import type { SaveTracking } from "./document.svelte";

  interface Props {
    /** The editor whose file may have changed under its edits. */
    editor: SaveTracking;
    /** The path of the file, relative to the project. */
    path: string;
  }

  let { editor, path }: Props = $props();
</script>

{#if editor.saveState === "conflict"}
  <Notice tone="danger">
    <p>
      {path} changed on disk while you were editing it. Load the file to see what
      is on disk; your edits stay in the undo history. Or keep your version, which
      overwrites the file.
    </p>
    {#if editor.conflictError}<p>{editor.conflictError.message}</p>{/if}
    <p class="buttons">
      <Button onclick={() => void editor.loadFile()}>Load the file</Button>
      <Button onclick={() => void editor.keepMine()}>Keep my version</Button>
    </p>
  </Notice>
{/if}
{#if editor.note}
  <Notice>{editor.note}</Notice>
{/if}

<style>
  p {
    margin: 0;
  }
  .buttons {
    display: flex;
    gap: var(--space-2);
    margin-top: var(--space-2);
  }
</style>
