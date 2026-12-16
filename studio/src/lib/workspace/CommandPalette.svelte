<script module lang="ts">
  /** A line of the palette. */
  export interface PaletteItem {
    /** Unique among the items. */
    id: string;
    /** Text shown, and matched against what is typed. */
    label: string;
    /** Extra text, shown in monospace and matched too, such as an id. */
    detail?: string;
    /** What choosing the line does. */
    run: () => void;
  }
</script>

<script lang="ts">
  import { rank } from "../search";

  interface Props {
    open: boolean;
    items: PaletteItem[];
  }

  let { open = $bindable(), items }: Props = $props();

  /** The most lines drawn; a library can be long, and nobody scrolls that far. */
  const MAX_SHOWN = 100;

  const uid = $props.id();
  let dialog: HTMLDialogElement | undefined = $state();
  let input: HTMLInputElement | undefined = $state();
  let opener: HTMLElement | null = null;
  let query = $state("");
  let index = $state(0);

  const results = $derived(
    rank(query, items, (item) =>
      item.detail ? `${item.label} ${item.detail}` : item.label,
    ).slice(0, MAX_SHOWN),
  );
  // The items can change while the palette is open (the library is fetched
  // again), so the chosen line is kept inside the results.
  const current = $derived(Math.max(0, Math.min(index, results.length - 1)));
  const active = $derived(results[current]);
  const optionId = (item: PaletteItem) => `${uid}-${item.id}`;

  // Keep the native dialog in step with `open`, as `ui/Dialog` does.
  $effect(() => {
    if (!dialog) return;
    if (open && !dialog.open) {
      opener = document.activeElement as HTMLElement | null;
      query = "";
      index = 0;
      dialog.showModal();
      input?.focus();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  });

  $effect(() => {
    if (active) {
      document
        .getElementById(optionId(active))
        ?.scrollIntoView?.({ block: "nearest" });
    }
  });

  function onclose() {
    open = false;
    opener?.focus();
    opener = null;
  }

  function choose(item: PaletteItem | undefined) {
    if (!item) return;
    // The effect above closes the dialog; `onclose` then returns the focus.
    open = false;
    item.run();
  }

  function onkeydown(event: KeyboardEvent) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      index = Math.min(results.length - 1, current + 1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      index = Math.max(0, current - 1);
    } else if (event.key === "Enter") {
      event.preventDefault();
      choose(active);
    }
  }

  // A click on the dialog element itself, not on its content, hit the backdrop.
  function onclick(event: MouseEvent) {
    if (event.target === dialog) dialog?.close();
  }
</script>

<dialog bind:this={dialog} aria-label="Command palette" {onclose} {onclick}>
  <input
    bind:this={input}
    bind:value={query}
    type="text"
    role="combobox"
    aria-label="Type a command or a name"
    aria-expanded="true"
    aria-controls="{uid}-list"
    aria-activedescendant={active ? optionId(active) : undefined}
    placeholder="Type a command or a name"
    autocomplete="off"
    spellcheck="false"
    oninput={() => (index = 0)}
    {onkeydown}
  />
  <ul id="{uid}-list" role="listbox" aria-label="Results">
    {#each results as item, i (item.id)}
      <!-- The keyboard drives the list from the input (aria-activedescendant). -->
      <!-- svelte-ignore a11y_click_events_have_key_events -->
      <li
        id={optionId(item)}
        role="option"
        aria-selected={i === current}
        class:active={i === current}
        onclick={() => choose(item)}
        onmousemove={() => (index = i)}
      >
        {item.label}
        {#if item.detail}<code>{item.detail}</code>{/if}
      </li>
    {/each}
  </ul>
  {#if results.length === 0}
    <p class="none" role="status">Nothing matches "{query}".</p>
  {/if}
</dialog>

<style>
  dialog {
    width: min(36rem, calc(100vw - 2 * var(--space-4)));
    margin: 12vh auto auto;
    padding: 0;
    color: var(--ink);
    background: var(--paper);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  dialog::backdrop {
    background: rgb(20 17 14 / 0.5);
  }
  input {
    width: 100%;
    padding: var(--space-3) var(--space-4);
    font: inherit;
    color: var(--ink);
    background: var(--surface);
    border: 0;
    border-bottom: var(--rule-width) solid var(--rule);
    border-radius: var(--radius-md) var(--radius-md) 0 0;
  }
  ul {
    max-height: 50vh;
    margin: 0;
    padding: var(--space-1);
    overflow-y: auto;
    list-style: none;
  }
  li {
    padding: var(--space-2) var(--space-3);
    font-size: var(--text-sm);
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  li {
    display: flex;
    justify-content: space-between;
    gap: var(--space-3);
  }
  li code {
    font-size: var(--text-xs);
    opacity: 0.8;
  }
  li.active {
    color: var(--accent-ink);
    background: var(--accent);
  }
  .none {
    margin: 0;
    padding: var(--space-3) var(--space-4);
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
