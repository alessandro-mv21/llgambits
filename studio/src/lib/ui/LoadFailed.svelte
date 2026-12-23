<script lang="ts">
  import Notice from "./Notice.svelte";

  interface Props {
    /** What was being loaded, as a noun phrase: "The Batch panel". */
    what: string;
  }

  let { what }: Props = $props();
</script>

<!-- A part of the studio is fetched when first shown; after a rebuild its file is gone. -->
<Notice tone="danger">
  {what} could not be loaded. Reload the page to try again.
</Notice>
