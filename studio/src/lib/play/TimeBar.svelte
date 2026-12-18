<script lang="ts">
  import SkipBack from "@lucide/svelte/icons/skip-back";
  import SkipForward from "@lucide/svelte/icons/skip-forward";
  import StepBack from "@lucide/svelte/icons/step-back";
  import StepForward from "@lucide/svelte/icons/step-forward";
  import IconButton from "../ui/IconButton.svelte";
  import Kbd from "../ui/Kbd.svelte";
  import { dialogIsOpen, isEditable } from "../ui/keys";

  interface Props {
    /** Commands carried out. */
    cursor: number;
    /** Commands of the history, those after the cursor included. */
    total: number;
    /** Whether a step has something to carry out. */
    canStep: boolean;
    /** The user asks to see the battle after this many commands. */
    ongoto: (index: number) => void;
    onstep: () => void;
    /** Run to where a manual team has to command, or to the end. */
    onrun: () => void;
  }

  let { cursor, total, canStep, ongoto, onstep, onrun }: Props = $props();

  const back = () => {
    if (cursor > 0) ongoto(cursor - 1);
  };
  const step = () => {
    if (canStep) onstep();
  };

  function onkeydown(event: KeyboardEvent) {
    if (
      event.defaultPrevented ||
      event.altKey ||
      event.ctrlKey ||
      event.metaKey ||
      dialogIsOpen() ||
      isEditable(event.target)
    )
      return;
    if (event.key === " ") {
      // On a button the browser presses it: that is the user's own action.
      if (
        event.target instanceof HTMLElement &&
        event.target.closest("button, a, summary")
      )
        return;
      event.preventDefault();
      step();
    } else if (event.key.toLowerCase() === "z" || event.key === "Backspace") {
      back();
    }
  }
</script>

<svelte:window {onkeydown} />

<div class="bar">
  <IconButton
    icon={SkipBack}
    label="Back to the start"
    disabled={cursor === 0}
    onclick={() => ongoto(0)}
  />
  <IconButton
    icon={StepBack}
    label="Back one command"
    aria-keyshortcuts="Z"
    disabled={cursor === 0}
    onclick={back}
  />
  <IconButton
    icon={StepForward}
    label="Step"
    aria-keyshortcuts="Space"
    disabled={!canStep}
    disabledReason="Nothing to carry out"
    onclick={step}
  />
  <IconButton
    icon={SkipForward}
    label="Run to the end"
    title="Run until a manual team has to command, or to the end"
    disabled={!canStep}
    disabledReason="Nothing to carry out"
    onclick={onrun}
  />
  <ol aria-label="Commands">
    {#each [...Array(total).keys()] as i (i)}
      <li>
        <button
          type="button"
          class="mark"
          class:done={i < cursor}
          aria-label="After command {i + 1}"
          aria-current={i + 1 === cursor ? "step" : undefined}
          onclick={() => ongoto(i + 1)}
        ></button>
      </li>
    {/each}
  </ol>
  <span class="keys"><Kbd>Space</Kbd> step <Kbd>Z</Kbd> back</span>
</div>

<style>
  .bar {
    display: flex;
    align-items: center;
    gap: var(--space-1);
    padding: 0 var(--space-3);
  }
  ol {
    display: flex;
    flex: 1;
    flex-wrap: wrap;
    gap: 2px;
    min-width: 0;
    margin: 0 var(--space-2);
    padding: 0;
    list-style: none;
  }
  .mark {
    width: 10px;
    height: 18px;
    padding: 0;
    background: var(--sunken);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  .mark.done {
    background: var(--ink-muted);
  }
  .mark[aria-current="step"] {
    background: var(--accent);
    border-color: var(--accent);
  }
  .keys {
    flex: none;
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
</style>
