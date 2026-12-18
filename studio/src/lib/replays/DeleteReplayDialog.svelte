<script lang="ts">
  import Button from "../ui/Button.svelte";
  import Dialog from "../ui/Dialog.svelte";

  interface Props {
    /** The replay to delete. */
    name: string;
    /** The user confirmed. */
    onconfirm: () => void;
    /** The dialog was closed, with or without confirming. */
    onclose: () => void;
  }

  let { name, onconfirm, onclose }: Props = $props();

  let open = $state(true);
</script>

<Dialog bind:open title="Delete replay" {onclose}>
  <p>
    Delete the replay <code>{name}</code>? It moves to the trash folder of the
    project.
  </p>
  {#snippet actions()}
    <Button onclick={() => (open = false)}>Cancel</Button>
    <Button
      variant="primary"
      onclick={() => {
        onconfirm();
        open = false;
      }}
    >
      Delete
    </Button>
  {/snippet}
</Dialog>

<style>
  p {
    margin: 0;
  }
</style>
