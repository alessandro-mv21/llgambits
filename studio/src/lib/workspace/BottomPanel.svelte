<script lang="ts">
  import type { Snippet } from "svelte";
  import Tabs from "../ui/Tabs.svelte";

  interface Props {
    /** Design shows the problems and the trash; Play shows the log. */
    mode: "design" | "play";
    /** How many problems the project has; shown on the Problems tab. */
    problems?: number;
    /** Id of the selected tab: "problems", "log", "replays", "batch" or "trash". */
    selected: string;
    /** Content of a tab, given its id. */
    children: Snippet<[string]>;
  }

  let {
    mode,
    problems = 0,
    selected = $bindable(),
    children,
  }: Props = $props();

  const tabs = $derived(
    mode === "play"
      ? [
          { id: "log", label: "Log" },
          { id: "replays", label: "Replays" },
          { id: "batch", label: "Batch" },
        ]
      : [
          { id: "problems", label: `Problems (${problems})` },
          { id: "replays", label: "Replays" },
          { id: "batch", label: "Batch" },
          { id: "trash", label: "Trash" },
        ],
  );
</script>

<div class="bottom">
  <Tabs label="Bottom panel" bind:selected {tabs}>
    {#snippet panel(id)}{@render children(id)}{/snippet}
  </Tabs>
</div>

<style>
  /* The panel fills the area it is given, so that a tab can scroll within it. */
  .bottom {
    box-sizing: border-box;
    height: 100%;
    min-height: 0;
    padding: var(--space-2) var(--space-3);
  }
</style>
