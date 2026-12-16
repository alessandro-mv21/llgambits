<script lang="ts">
  import type { Snippet } from "svelte";
  import Tabs from "../ui/Tabs.svelte";

  interface Props {
    /** How many problems the project has; shown on the tab. */
    problems: number;
    /** Id of the selected tab; only "problems" exists for now. */
    selected?: string;
    /** Content of the Problems tab. */
    children: Snippet;
  }

  let {
    problems,
    selected = $bindable("problems"),
    children,
  }: Props = $props();
</script>

<div class="bottom">
  <Tabs
    label="Bottom panel"
    bind:selected
    tabs={[{ id: "problems", label: `Problems (${problems})` }]}
  >
    {#snippet panel()}{@render children()}{/snippet}
  </Tabs>
</div>

<style>
  .bottom {
    padding: var(--space-2) var(--space-3);
  }
</style>
