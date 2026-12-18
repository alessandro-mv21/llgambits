<script lang="ts">
  import { onMount } from "svelte";
  import { displayName, project } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import Select from "../ui/Select.svelte";
  import TextField from "../ui/TextField.svelte";
  import { battle, MANUAL } from "./battle.svelte";

  onMount(() => void battle.loadControllers());

  const scenarios = $derived(
    project.library.filter((entry) => entry.kind === "scenarios"),
  );
  const playable = $derived(scenarios.filter((entry) => entry.playable));

  let chosen = $state("");
  let seedText = $state(String(project.summary?.seed ?? 0));
  let player = $state(MANUAL);
  let opponent = $state("");

  /** The chosen scenario if it can still be played, else the first that can. */
  const scenario = $derived(
    playable.find((entry) => entry.id === chosen)?.id ?? playable[0]?.id ?? "",
  );
  const options = $derived([
    { value: MANUAL, label: "Manual" },
    ...battle.controllers.map((name) => ({ value: name, label: name })),
  ]);
  /** The opponent plays itself with the first controller unless the user chose. */
  const opponentChoice = $derived(opponent || battle.controllers[0] || MANUAL);
  const seed = $derived(seedText.trim() === "" ? NaN : Number(seedText));
  const seedValid = $derived(Number.isInteger(seed));
  const problem = $derived(
    scenario === ""
      ? "No scenario can be played"
      : !seedValid
        ? "The seed must be a whole number"
        : "",
  );

  function start(event: SubmitEvent) {
    event.preventDefault();
    if (problem !== "") return;
    void battle.start({
      scenario,
      seed,
      controllers: { player, opponent: opponentChoice },
    });
  }
</script>

<form onsubmit={start}>
  <h2>New battle</h2>
  <fieldset>
    <legend>Scenario</legend>
    {#each scenarios as entry (entry.id)}
      {@const unplayable = !entry.playable}
      <label class:unplayable>
        <input
          type="radio"
          name="scenario"
          value={entry.id}
          checked={scenario === entry.id}
          disabled={unplayable}
          onchange={() => (chosen = entry.id)}
        />
        <span class="name">{displayName(entry)}</span>
        {#if unplayable}
          <span class="reason">
            {entry.unplayable_reason ?? "It cannot be played."}
          </span>
        {/if}
      </label>
    {:else}
      <p class="none">The project has no scenario.</p>
    {/each}
  </fieldset>
  <div class="row">
    <TextField
      label="Seed"
      inputmode="numeric"
      bind:value={seedText}
      error={seedValid ? undefined : "The seed must be a whole number"}
    />
    <Select label="Player" {options} bind:value={player} />
    <Select
      label="Opponent"
      {options}
      value={opponentChoice}
      onchange={(event) => (opponent = event.currentTarget.value)}
    />
  </div>
  <Button
    type="submit"
    variant="primary"
    disabled={problem !== "" || battle.busy}
    disabledReason={problem || undefined}
  >
    Start battle
  </Button>
</form>

<style>
  form {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
    align-items: flex-start;
    max-width: 40rem;
    padding: var(--space-4);
  }
  h2 {
    margin: 0;
    font-size: var(--text-lg);
  }
  fieldset {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    width: 100%;
    margin: 0;
    padding: var(--space-3);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  legend {
    padding: 0 var(--space-1);
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  label {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-2);
    align-items: baseline;
    font-size: var(--text-sm);
  }
  .unplayable .name {
    color: var(--ink-muted);
  }
  .reason {
    flex-basis: 100%;
    padding-left: var(--space-5);
    font-family: var(--font-mono);
    font-size: var(--text-xs);
    color: var(--danger);
    overflow-wrap: anywhere;
  }
  .none {
    margin: 0;
    color: var(--ink-muted);
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3);
  }
</style>
