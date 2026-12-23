<script lang="ts">
  import { onMount } from "svelte";
  import { asApiError, type ApiError } from "../api/client";
  import { battle } from "../play/battle.svelte";
  import { displayName, project } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";
  import Select from "../ui/Select.svelte";
  import TextField from "../ui/TextField.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import SessionLost from "../play/SessionLost.svelte";
  import { batch } from "./batch.svelte";
  import BatchResults from "./BatchResults.svelte";

  interface Props {
    /** A battle of the batch was opened as the battle of Play. */
    onplay?: () => void;
    /** Offers to go back to the Design mode, when the batch is lost. */
    ondesign?: () => void;
  }

  let { onplay, ondesign }: Props = $props();

  const MAX_BATTLES = 1000;

  // The batch goes on while another tab is shown: only the stream is closed.
  onMount(() => {
    void battle.loadControllers();
    batch.follow();
    return () => batch.release();
  });

  const playable = $derived(
    project.library.filter(
      (entry) => entry.kind === "scenarios" && entry.playable,
    ),
  );
  const unplayable = $derived(
    project.library.filter(
      (entry) => entry.kind === "scenarios" && !entry.playable,
    ),
  );

  let chosen = $state(batch.setup?.scenario ?? "");
  let firstText = $state(
    String(batch.setup?.seeds.first ?? project.summary?.seed ?? 0),
  );
  let countText = $state(String(batch.setup?.seeds.count ?? 100));
  let player = $state(batch.setup?.controllers.player ?? "");
  let opponent = $state(batch.setup?.controllers.opponent ?? "");
  let openError: ApiError | null = $state(null);

  const scenario = $derived(
    playable.find((entry) => entry.id === chosen)?.id ?? playable[0]?.id ?? "",
  );
  const options = $derived(
    battle.controllers.map((name) => ({ value: name, label: name })),
  );
  const playerChoice = $derived(player || battle.controllers[0] || "");
  const opponentChoice = $derived(opponent || battle.controllers[0] || "");
  const first = $derived(firstText.trim() === "" ? NaN : Number(firstText));
  const count = $derived(countText.trim() === "" ? NaN : Number(countText));
  const firstProblem = $derived(
    Number.isInteger(first)
      ? undefined
      : "The first seed must be a whole number",
  );
  const countProblem = $derived(
    Number.isInteger(count) && count >= 1 && count <= MAX_BATTLES
      ? undefined
      : `The number of battles must be from 1 to ${MAX_BATTLES}`,
  );
  const problem = $derived(
    scenario === ""
      ? "No scenario can be played"
      : playerChoice === "" || opponentChoice === ""
        ? "No controller is registered"
        : (firstProblem ?? countProblem ?? ""),
  );

  function run(event: SubmitEvent) {
    event.preventDefault();
    if (problem !== "") return;
    openError = null;
    void batch.start({
      scenario,
      seeds: { first, count },
      controllers: { player: playerChoice, opponent: opponentChoice },
    });
  }

  async function open(seed: number) {
    openError = null;
    try {
      await batch.open(seed);
      onplay?.();
    } catch (failure) {
      openError = asApiError(failure);
    }
  }
</script>

<form onsubmit={run}>
  <div class="row">
    <Select
      label="Scenario"
      options={playable.map((entry) => ({
        value: entry.id,
        label: displayName(entry),
      }))}
      value={scenario}
      onchange={(event) => (chosen = event.currentTarget.value)}
    />
    <TextField
      label="First seed"
      inputmode="numeric"
      bind:value={firstText}
      error={firstProblem}
    />
    <TextField
      label="Battles"
      inputmode="numeric"
      bind:value={countText}
      error={countProblem}
    />
    <Select
      label="Player"
      {options}
      value={playerChoice}
      onchange={(event) => (player = event.currentTarget.value)}
    />
    <Select
      label="Opponent"
      {options}
      value={opponentChoice}
      onchange={(event) => (opponent = event.currentTarget.value)}
    />
    <Button
      type="submit"
      variant="primary"
      disabled={problem !== "" || batch.running}
      disabledReason={problem || undefined}
    >
      Run batch
    </Button>
  </div>
  {#each unplayable as entry (entry.id)}
    <p class="reason">
      {displayName(entry)} cannot be played: {entry.unplayable_reason ??
        "unknown reason"}
    </p>
  {/each}
  <p class="note">
    Results are only as good as the controllers. Today only <code>basic</code>
    exists, and it is minimal.
  </p>
</form>

{#if batch.error}
  <ErrorNotice error={batch.error} />
{/if}
{#if batch.lost}
  <SessionLost what="batch" {ondesign} />
{/if}
{#if openError}
  <ErrorNotice error={openError} ondismiss={() => (openError = null)} />
{/if}

{#if batch.running}
  <div class="progress">
    <progress aria-label="Batch progress" max={batch.total} value={batch.done}
    ></progress>
    <span>{batch.done} of {batch.total} battles</span>
    <Button onclick={() => void batch.cancel()}>Cancel</Button>
  </div>
{/if}

{#if batch.view}
  {@const view = batch.view}
  {#if view.error}
    <Notice tone="danger">
      <p>The batch stopped because a battle failed: {view.error}</p>
    </Notice>
  {:else if view.cancelled}
    <Notice>
      <p>
        The batch was cancelled after {view.done} of {view.total} battles.
      </p>
    </Notice>
  {/if}
  <BatchResults {view} exportUrl={batch.exportUrl} onopen={open} />
{/if}

<style>
  form {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    margin-bottom: var(--space-3);
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3);
    align-items: flex-end;
  }
  .reason {
    margin: 0;
    font-family: var(--font-mono);
    font-size: var(--text-xs);
    color: var(--danger);
    overflow-wrap: anywhere;
  }
  .note {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .progress {
    display: flex;
    gap: var(--space-3);
    align-items: center;
    margin-bottom: var(--space-3);
    font-size: var(--text-sm);
  }
  progress {
    width: 16rem;
  }
</style>
