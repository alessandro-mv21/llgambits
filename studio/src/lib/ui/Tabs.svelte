<script lang="ts">
  import type { Snippet } from "svelte";

  interface Tab {
    id: string;
    label: string;
  }

  interface Props {
    tabs: Tab[];
    /** Id of the selected tab. */
    selected: string;
    /** Accessible name of the tab list. */
    label: string;
    /** Content of the selected tab, given its id. */
    panel: Snippet<[string]>;
  }

  let { tabs, selected = $bindable(), label, panel }: Props = $props();

  const uid = $props.id();
  let buttons: HTMLButtonElement[] = $state([]);

  function onkeydown(event: KeyboardEvent, index: number) {
    const last = tabs.length - 1;
    const target =
      event.key === "ArrowRight"
        ? index === last
          ? 0
          : index + 1
        : event.key === "ArrowLeft"
          ? index === 0
            ? last
            : index - 1
          : event.key === "Home"
            ? 0
            : event.key === "End"
              ? last
              : null;
    if (target === null) return;
    event.preventDefault();
    selected = tabs[target].id;
    buttons[target]?.focus();
  }
</script>

<div class="tabs">
  <div role="tablist" aria-label={label}>
    {#each tabs as tab, index (tab.id)}
      <button
        bind:this={buttons[index]}
        type="button"
        role="tab"
        id="{uid}-tab-{tab.id}"
        aria-selected={selected === tab.id}
        aria-controls="{uid}-panel-{tab.id}"
        tabindex={selected === tab.id ? 0 : -1}
        onclick={() => (selected = tab.id)}
        onkeydown={(event) => onkeydown(event, index)}
      >
        {tab.label}
      </button>
    {/each}
  </div>
  <div
    role="tabpanel"
    id="{uid}-panel-{selected}"
    aria-labelledby="{uid}-tab-{selected}"
    tabindex="0"
  >
    {@render panel(selected)}
  </div>
</div>

<style>
  [role="tablist"] {
    display: flex;
    gap: var(--space-1);
    border-bottom: var(--rule-width) solid var(--rule);
  }
  [role="tab"] {
    padding: var(--space-2) var(--space-3);
    margin-bottom: -1px;
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink-muted);
    background: transparent;
    border: var(--rule-width) solid transparent;
    border-bottom: 2px solid transparent;
    border-radius: var(--radius-sm) var(--radius-sm) 0 0;
    cursor: pointer;
  }
  [role="tab"]:hover {
    color: var(--ink);
  }
  [role="tab"][aria-selected="true"] {
    color: var(--ink);
    font-weight: 600;
    border-bottom-color: var(--accent);
  }
  [role="tabpanel"] {
    padding-top: var(--space-3);
  }
</style>
