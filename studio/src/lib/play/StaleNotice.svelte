<script lang="ts">
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";

  interface Props {
    /** Start the battle again on the current content. */
    onrestart: () => void;
    /** See where the battle first differs on the current content. */
    onchanges: () => void;
  }

  let { onrestart, onchanges }: Props = $props();
</script>

<Notice inline>
  <p>The content changed since this battle started</p>
  <Button onclick={onrestart}>Restart on the new content</Button>
  <Button onclick={onchanges}>Replay with changes</Button>
</Notice>
