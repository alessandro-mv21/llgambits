<script module lang="ts">
  /** A line of a menu. */
  export interface MenuItem {
    label: string;
    /** The key that does the same outside the menu, shown beside the label. */
    shortcut?: string;
    run: () => void;
  }
</script>

<script lang="ts">
  import { onMount } from "svelte";
  import Kbd from "./Kbd.svelte";

  interface Props {
    /** Accessible name of the menu. */
    label: string;
    items: MenuItem[];
    /** Where the menu opens, in viewport pixels: its top left corner. */
    x: number;
    y: number;
    /** Called when the menu is done, whether or not an item was chosen. */
    onclose: () => void;
  }

  let { label, items, x, y, onclose }: Props = $props();

  // Wide and tall enough for the biggest menu; keeps it inside the window.
  const WIDTH = 240;
  const HEIGHT = 200;
  const left = $derived(Math.max(0, Math.min(x, window.innerWidth - WIDTH)));
  const top = $derived(Math.max(0, Math.min(y, window.innerHeight - HEIGHT)));

  let menu: HTMLElement | undefined = $state();
  let opener: HTMLElement | null = null;

  const buttons = () =>
    Array.from(menu?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? []);

  onMount(() => {
    opener = document.activeElement as HTMLElement | null;
    buttons()[0]?.focus();
  });

  /** Closes and gives the focus back to what had it before the menu. */
  function finish(restoreFocus: boolean) {
    if (restoreFocus) opener?.focus();
    onclose();
  }

  function choose(item: MenuItem) {
    finish(true);
    item.run();
  }

  function onkeydown(event: KeyboardEvent) {
    const all = buttons();
    const at = all.indexOf(document.activeElement as HTMLElement);
    let target: number | null = null;
    switch (event.key) {
      case "ArrowDown":
        target = (at + 1) % all.length;
        break;
      case "ArrowUp":
        target = (at - 1 + all.length) % all.length;
        break;
      case "Home":
        target = 0;
        break;
      case "End":
        target = all.length - 1;
        break;
      case "Escape":
        event.preventDefault();
        finish(true);
        return;
      case "Tab":
        // The menu is not a place to tab through: leave it.
        event.preventDefault();
        finish(true);
        return;
    }
    if (target === null) return;
    event.preventDefault();
    all[target]?.focus();
  }

  // A press anywhere else closes the menu; the focus goes where it was put.
  function onpointerdown(event: PointerEvent) {
    if (!menu?.contains(event.target as Node)) finish(false);
  }
</script>

<svelte:window {onpointerdown} />

<div
  bind:this={menu}
  class="menu"
  role="menu"
  aria-label={label}
  tabindex="-1"
  style:left="{left}px"
  style:top="{top}px"
  {onkeydown}
>
  {#each items as item (item.label)}
    <button
      type="button"
      role="menuitem"
      tabindex="-1"
      onclick={() => choose(item)}
    >
      <span>{item.label}</span>
      {#if item.shortcut}<Kbd>{item.shortcut}</Kbd>{/if}
    </button>
  {/each}
</div>

<style>
  .menu {
    position: fixed;
    z-index: 20;
    display: flex;
    flex-direction: column;
    min-width: 12rem;
    padding: var(--space-1);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  button {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-4);
    min-height: 28px;
    padding: 0 var(--space-2);
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink);
    text-align: left;
    background: transparent;
    border: 0;
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  button:hover,
  button:focus-visible {
    background: var(--sunken);
  }
  button:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
</style>
