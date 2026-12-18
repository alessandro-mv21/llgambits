<script lang="ts">
  import { onMount } from "svelte";
  import type { DialogueLine } from "./log";

  interface Props {
    /** What is said, in order. */
    lines: DialogueLine[];
    /** Milliseconds after which it goes away by itself; null waits for the user. */
    delay: number | null;
    ondismiss: () => void;
  }

  let { lines, delay, ondismiss }: Props = $props();

  let panel: HTMLElement | undefined = $state();

  $effect(() => {
    if (delay === null) return;
    const timer = setTimeout(ondismiss, delay);
    return () => clearTimeout(timer);
  });

  // Enter dismisses it, unless it is meant for a button or a field.
  function onkeydown(event: KeyboardEvent) {
    if (event.key !== "Enter" || event.defaultPrevented) return;
    const target = event.target;
    if (
      target instanceof HTMLElement &&
      target !== document.body &&
      !panel?.contains(target)
    )
      return;
    event.preventDefault();
    ondismiss();
  }

  onMount(() => panel?.focus({ preventScroll: true }));
</script>

<svelte:window {onkeydown} />

<div class="overlay">
  <button bind:this={panel} type="button" class="speech" onclick={ondismiss}>
    {#each lines as line, i (i)}
      <p>
        {#if line.speaker}<strong>{line.speaker}</strong>{/if}
        <span>{line.text}</span>
      </p>
    {/each}
    {#if delay === null}<small>Click or press Enter to go on</small>{/if}
  </button>
</div>

<style>
  .overlay {
    position: absolute;
    inset: auto var(--space-4) var(--space-4);
    display: flex;
    justify-content: center;
    pointer-events: none;
  }
  .speech {
    max-width: 36rem;
    padding: var(--space-3) var(--space-4);
    font: inherit;
    text-align: left;
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-left: 3px solid var(--accent);
    border-radius: var(--radius-md);
    cursor: pointer;
    pointer-events: auto;
  }
  p {
    margin: 0 0 var(--space-1);
  }
  strong {
    display: block;
    font-size: var(--text-sm);
    color: var(--accent);
  }
  small {
    color: var(--ink-muted);
  }
</style>
