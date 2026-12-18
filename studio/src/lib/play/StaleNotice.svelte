<script lang="ts">
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";

  let { onrestart }: { onrestart: () => void } = $props();
</script>

<Notice>
  <p>The content changed since this battle started</p>
  <Button onclick={onrestart}>Restart on the new content</Button>
</Notice>
