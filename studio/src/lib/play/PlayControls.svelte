<script lang="ts">
  import Button from "../ui/Button.svelte";
  import Select from "../ui/Select.svelte";
  import type { Speed } from "./battle.svelte";

  interface Props {
    /** Whether automatic play is going. */
    running: boolean;
    /** Whether there is something to carry out. */
    canPlay: boolean;
    speed: Speed;
    onplay: () => void;
    onpause: () => void;
    onspeed: (speed: Speed) => void;
    /** Start the same battle again, with the contents the project has now. */
    onrestart: () => void;
    /** Save the battle, up to its cursor, as a replay. */
    onsave: () => void;
  }

  let {
    running,
    canPlay,
    speed,
    onplay,
    onpause,
    onspeed,
    onrestart,
    onsave,
  }: Props = $props();

  const SPEEDS: { value: Speed; label: string }[] = [
    { value: "off", label: "Off" },
    { value: "normal", label: "Normal" },
    { value: "fast", label: "Fast" },
  ];
</script>

<div class="controls">
  {#if running}
    <Button onclick={onpause}>Pause</Button>
  {:else}
    <Button
      variant="primary"
      disabled={!canPlay}
      disabledReason="Nothing to carry out"
      onclick={onplay}
    >
      Run
    </Button>
  {/if}
  <Select
    label="Speed"
    value={speed}
    options={SPEEDS}
    onchange={(event) => onspeed(event.currentTarget.value as Speed)}
  />
  <Button variant="quiet" onclick={onrestart}>Restart</Button>
  <Button variant="quiet" onclick={onsave}>Save replay</Button>
</div>

<style>
  .controls {
    display: flex;
    align-items: flex-end;
    gap: var(--space-2);
    padding: var(--space-1) var(--space-3);
  }
</style>
