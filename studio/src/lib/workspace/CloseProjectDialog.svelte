<script lang="ts">
  import Button from "../ui/Button.svelte";
  import Dialog from "../ui/Dialog.svelte";

  interface Props {
    /** The names of the definitions whose changes are not saved. */
    names: string[];
    /** The project stays open; the dialog closed without the user giving them up. */
    onkeep: () => void;
    /** The user chose to close the project and lose the changes. */
    ondiscard: () => void;
  }

  let { names, onkeep, ondiscard }: Props = $props();

  let open = $state(true);
  let discard = false;
</script>

<Dialog
  bind:open
  title="Close the project without saving?"
  autofocus="footer button"
  onclose={() => (discard ? ondiscard() : onkeep())}
>
  <p>
    The changes to {names.join(", ")} are not saved. Closing the project loses them.
  </p>
  {#snippet actions()}
    <Button onclick={() => (open = false)}>Keep the project open</Button>
    <Button
      onclick={() => {
        discard = true;
        open = false;
      }}
    >
      Close and lose the changes
    </Button>
  {/snippet}
</Dialog>

<style>
  p {
    margin: 0;
    font-size: var(--text-sm);
  }
</style>
