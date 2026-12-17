<script lang="ts">
  import type { Snippet } from "svelte";
  import Tabs from "../ui/Tabs.svelte";

  interface Props {
    /** How many problems the project has; shown on the tab. */
    problems: number;
    /** Id of the selected tab: "problems" or "trash". */
    selected?: string;
    /** Content of a tab, given its id. */
    children: Snippet<[string]>;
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
    tabs={[
      { id: "problems", label: `Problems (${problems})` },
      { id: "trash", label: "Trash" },
    ]}
  >
    {#snippet panel(id)}{@render children(id)}{/snippet}
  </Tabs>
</div>

<style>
  .bottom {
    padding: var(--space-2) var(--space-3);
  }
</style>
