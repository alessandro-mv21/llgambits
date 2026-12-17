<script lang="ts">
  import Button from "../ui/Button.svelte";
  import Dialog from "../ui/Dialog.svelte";

  interface Props {
    /** The name of the definition in the tab. */
    name: string;
    /** Why its changes are not saved, in words. */
    reason: string;
    /** The tab stays open; the dialog closed without the user giving them up. */
    onkeep: () => void;
    /** The user chose to close the tab and lose the changes. */
    ondiscard: () => void;
  }

  let { name, reason, onkeep, ondiscard }: Props = $props();

  let open = $state(true);
  let discard = false;
</script>

<Dialog
  bind:open
  title="Close {name} without saving?"
  autofocus="footer button"
  onclose={() => (discard ? ondiscard() : onkeep())}
>
  <p>
    The changes to <strong>{name}</strong> are not saved: {reason}. Closing the
    tab loses them.
  </p>
  {#snippet actions()}
    <Button onclick={() => (open = false)}>Keep the tab open</Button>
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
