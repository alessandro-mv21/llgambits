<script lang="ts">
  import TriangleAlert from "@lucide/svelte/icons/triangle-alert";

  interface Props {
    /** How many problems; at least one. */
    count: number;
  }

  let { count }: Props = $props();

  const words = $derived(`${count} ${count === 1 ? "problem" : "problems"}`);
</script>

<!-- An icon and the count, so that colour is not all that says it. -->
<span class="mark" title={words}>
  <TriangleAlert size={12} aria-hidden="true" />
  <span aria-hidden="true">{count}</span>
  <span class="visually-hidden">{words}</span>
</span>

<style>
  .mark {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    font-size: var(--text-xs);
    color: var(--danger);
  }
</style>
