<script lang="ts">
  import Copy from "@lucide/svelte/icons/copy";
  import Plus from "@lucide/svelte/icons/plus";
  import Trash2 from "@lucide/svelte/icons/trash-2";
  import { tick } from "svelte";
  import Badge from "../ui/Badge.svelte";
  import Button from "../ui/Button.svelte";
  import IconButton from "../ui/IconButton.svelte";

  interface Props {
    /** Heading of the list. */
    title: string;
    /** What one entry is called: "effect". */
    singular: string;
    /** The key of the list in the definition: `effects`. */
    list: string;
    /** How many entries it has. */
    count: number;
    /** The sentence of each entry by its path (`effects[0]`); null when it is incomplete. */
    sentences: Readonly<Record<string, string | null>>;
    /** What is wrong with an entry, by its path. */
    problemsOf: (path: string) => string[];
    /** The path of the selected entry; anything else selects none here. */
    selected: string;
    /**
     * The names of the types an entry can be of, when it can be of several;
     * adding then asks which. Null when there is one.
     */
    variants: string[] | null;
    onselect: (path: string) => void;
    onadd: (variant?: number) => void;
    onduplicate: (index: number) => void;
    ondelete: (index: number) => void;
    onmove: (from: number, to: number) => void;
  }

  let {
    title,
    singular,
    list,
    count,
    sentences,
    problemsOf,
    selected,
    variants,
    onselect,
    onadd,
    onduplicate,
    ondelete,
    onmove,
  }: Props = $props();

  const uid = $props.id();
  const path = (index: number) => `${list}[${index}]`;
  const label = (index: number) => `${singular} ${index + 1}`;

  const indices = $derived(Array.from({ length: count }, (_, i) => i));
  let buttons: (HTMLButtonElement | undefined)[] = $state([]);
  let dragging: number | null = $state(null);
  let over: number | null = $state(null);

  async function moveFocused(from: number, to: number) {
    if (to < 0 || to >= count) return;
    onmove(from, to);
    // The row at the new place shows the entry now: the focus goes there.
    await tick();
    buttons[to]?.focus();
  }

  function onkeydown(event: KeyboardEvent, index: number) {
    if (
      !event.altKey ||
      event.ctrlKey ||
      event.metaKey ||
      event.shiftKey ||
      (event.key !== "ArrowUp" && event.key !== "ArrowDown")
    ) {
      return;
    }
    event.preventDefault();
    void moveFocused(index, index + (event.key === "ArrowUp" ? -1 : 1));
  }

  function drop(event: DragEvent, index: number) {
    if (dragging === null) return;
    event.preventDefault();
    const from = dragging;
    dragging = over = null;
    onmove(from, index);
  }
</script>

<section class="list" aria-labelledby="{uid}-title">
  <header>
    <h3 id="{uid}-title">{title}</h3>
    {#if variants}
      <select
        class="add"
        aria-label="Add {singular}"
        onchange={(event) => {
          const chosen = event.currentTarget.value;
          event.currentTarget.value = "";
          if (chosen !== "") onadd(Number(chosen));
        }}
      >
        <option value="" selected disabled>Add {singular}…</option>
        {#each variants as variant, i (i)}
          <option value={String(i)}>{variant}</option>
        {/each}
      </select>
    {:else}
      <Button variant="quiet" onclick={() => onadd()}>
        <Plus size={16} aria-hidden="true" />Add {singular}
      </Button>
    {/if}
  </header>
  {#if count === 0}
    <p class="none">No {title.toLowerCase()} yet.</p>
  {:else}
    <ol>
      {#each indices as i (i)}
        {@const sentence = sentences[path(i)] ?? null}
        {@const problems = problemsOf(path(i))}
        <li
          class:selected={selected === path(i)}
          class:over={over === i && dragging !== i}
          draggable="true"
          ondragstart={(event) => {
            dragging = i;
            event.dataTransfer?.setData("text/plain", String(i));
            if (event.dataTransfer) event.dataTransfer.effectAllowed = "move";
          }}
          ondragover={(event) => {
            if (dragging === null) return;
            event.preventDefault();
            over = i;
          }}
          ondrop={(event) => drop(event, i)}
          ondragend={() => (dragging = over = null)}
        >
          <button
            type="button"
            class="sentence"
            bind:this={buttons[i]}
            aria-current={selected === path(i) ? "true" : undefined}
            onclick={() => onselect(path(i))}
            onkeydown={(event) => onkeydown(event, i)}
          >
            <span class="number" aria-hidden="true">{i + 1}</span>
            <span class="text" class:incomplete={sentence === null}>
              {sentence ?? `Incomplete ${singular}`}
            </span>
            {#if sentence === null || problems.length > 0}
              <Badge tone="danger">!</Badge>
              <span class="visually-hidden">
                Problem: {problems.length > 0
                  ? problems.join(" ")
                  : `this ${singular} is incomplete.`}
              </span>
            {/if}
          </button>
          <span class="tools">
            <IconButton
              icon={Copy}
              label="Duplicate {label(i)}"
              onclick={() => onduplicate(i)}
            />
            <IconButton
              icon={Trash2}
              label="Delete {label(i)}"
              onclick={() => ondelete(i)}
            />
          </span>
        </li>
      {/each}
    </ol>
  {/if}
</section>

<style>
  .list {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2);
  }
  h3 {
    margin: 0;
    font-size: var(--text-md);
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  ol {
    margin: 0;
    padding: 0;
    list-style: none;
    border: var(--rule-width) solid var(--rule);
    border-radius: var(--radius-md);
    background: var(--surface);
  }
  li {
    display: flex;
    align-items: center;
    gap: var(--space-1);
    padding: 0 var(--space-1) 0 0;
    border-top: var(--rule-width) solid var(--rule);
    border-left: 3px solid transparent;
    cursor: grab;
  }
  li:first-child {
    border-top-color: transparent;
  }
  li.selected {
    background: var(--sunken);
    border-left-color: var(--accent);
  }
  li.over {
    box-shadow: inset 0 2px 0 var(--accent);
  }
  .sentence {
    display: flex;
    flex: 1;
    align-items: baseline;
    gap: var(--space-2);
    min-width: 0;
    padding: var(--space-2);
    font: inherit;
    font-size: var(--text-sm);
    text-align: left;
    color: var(--ink);
    background: none;
    border: 0;
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  .number {
    flex: none;
    min-width: 1.5em;
    font-family: var(--font-mono);
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  .text {
    flex: 1;
    overflow-wrap: anywhere;
  }
  .incomplete {
    color: var(--ink-muted);
    font-style: italic;
  }
  .tools {
    display: flex;
    flex: none;
  }
  .add {
    min-height: 32px;
    padding: var(--space-1) var(--space-2);
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
</style>
