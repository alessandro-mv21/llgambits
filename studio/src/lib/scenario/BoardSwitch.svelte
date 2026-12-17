<script lang="ts">
  import { isDoc, type EditorState } from "../editor/editor.svelte";
  import Button from "../ui/Button.svelte";
  import Dialog from "../ui/Dialog.svelte";
  import { addBoard, removeBoard } from "./edit";

  interface Props {
    /** The editor of the scenario. */
    editor: EditorState;
  }

  let { editor }: Props = $props();

  const on = $derived(isDoc(editor.data?.board));

  let asking = $state(false);
  let confirmed = false;

  function change(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    if (editor.data === null) return;
    if (input.checked) {
      editor.edit(addBoard(editor.data));
      return;
    }
    // Taking the board away loses what is on it: the box stays on until asked.
    input.checked = true;
    asking = true;
  }

  function closed() {
    if (!confirmed || editor.data === null) return;
    confirmed = false;
    editor.edit(removeBoard(editor.data));
  }
</script>

<label class="switch">
  <input type="checkbox" role="switch" checked={on} onchange={change} />
  Board
</label>

<Dialog
  bind:open={asking}
  title="Remove the board"
  autofocus="footer button"
  onclose={closed}
>
  <p>
    Remove the board? The positions, elevation, obstacles and zones are dropped.
  </p>
  {#snippet actions()}
    <Button onclick={() => (asking = false)}>Keep the board</Button>
    <Button
      variant="primary"
      onclick={() => {
        confirmed = true;
        asking = false;
      }}
    >
      Remove the board
    </Button>
  {/snippet}
</Dialog>

<style>
  .switch {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    font-size: var(--text-sm);
    font-weight: 600;
  }
  p {
    margin: 0;
    font-size: var(--text-sm);
  }
</style>
