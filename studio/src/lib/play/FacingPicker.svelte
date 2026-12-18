<script lang="ts">
  import ArrowUp from "@lucide/svelte/icons/arrow-up";
  import { onMount } from "svelte";
  import { ARROW_FACING, TURN } from "../board/geometry";
  import type { Facing } from "../content/types";
  import Button from "../ui/Button.svelte";
  import { dialogIsOpen, isEditable } from "../ui/keys";

  interface Props {
    /** The facings the turn can end with, the current one first. */
    facings: Facing[];
    /** A facing is picked: the turn ends facing it. */
    onpick: (facing: Facing) => void;
  }

  let { facings, onpick }: Props = $props();

  const NAMES: Record<Facing, string> = {
    up: "Up",
    right: "Right",
    down: "Down",
    left: "Left",
  };

  let group: HTMLElement;

  // The current facing has the focus, so that Enter keeps it.
  onMount(() => group.querySelector("button")?.focus());

  // An arrow key turns the unit that way, wherever the focus is, unless it
  // already did something: moved the board cursor, a list, a field or a dialog.
  function onkeydown(event: KeyboardEvent) {
    const facing = ARROW_FACING[event.key];
    if (
      !facing ||
      event.defaultPrevented ||
      dialogIsOpen() ||
      isEditable(event.target) ||
      !facings.includes(facing) ||
      event.altKey ||
      event.ctrlKey ||
      event.metaKey ||
      event.shiftKey
    )
      return;
    event.preventDefault();
    onpick(facing);
  }
</script>

<svelte:window {onkeydown} />

<div bind:this={group} role="group" aria-label="Facing">
  {#each facings as facing, i (facing)}
    <Button onclick={() => onpick(facing)}>
      <span
        style:display="inline-block"
        style:transform="rotate({TURN[facing]}deg)"
      >
        <ArrowUp size={14} aria-hidden="true" />
      </span>
      {NAMES[facing]}{i === 0 ? " (current)" : ""}
    </Button>
  {/each}
</div>

<style>
  div {
    display: inline-flex;
    gap: var(--space-1);
  }
</style>
