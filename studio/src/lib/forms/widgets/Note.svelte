<script lang="ts">
  interface Props {
    /** What to say; nothing while there is nothing to say. */
    text?: string;
  }

  let { text = "" }: Props = $props();
</script>

<!-- The region stays in place, so that a screen reader announces what it comes to say. -->
<p class="note" role="status">{text}</p>

<style>
  .note {
    margin: 0;
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
</style>
