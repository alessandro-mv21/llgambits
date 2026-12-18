<script lang="ts">
  import Button from "../ui/Button.svelte";
  import type { components } from "../api/schema";
  import { REASONS, RESULTS } from "./outcome";

  type Outcome = components["schemas"]["OutcomeView"];
  type Objective = components["schemas"]["ObjectiveView"];

  interface Props {
    outcome: Outcome;
    /** The objectives of the scenario; the ones that held are marked. */
    objectives: Objective[];
    onrestart: () => void;
    /** Save the battle as a replay. */
    onsave: () => void;
    /** Play the battle again on the current content, to see what differs. */
    onchanges: () => void;
  }

  let { outcome, objectives, onrestart, onsave, onchanges }: Props = $props();
</script>

<div class="summary">
  <div>
    <h3>{RESULTS[outcome.result]}</h3>
    <p>
      {REASONS[outcome.reason] ?? outcome.reason} · {outcome.turns}
      {outcome.turns === 1 ? "turn" : "turns"}
    </p>
  </div>
  {#if objectives.length > 0}
    <ul aria-label="Objectives">
      {#each objectives as objective (objective.id)}
        <li>
          {objective.text}
          {#if outcome.objectives.includes(objective.id)}
            <span class="held">held</span>
          {/if}
        </li>
      {/each}
    </ul>
  {/if}
  <div class="actions">
    <Button onclick={onrestart}>Restart battle</Button>
    <Button onclick={onsave}>Save replay</Button>
    <Button onclick={onchanges}>Replay with changes</Button>
  </div>
</div>

<style>
  .summary {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-4);
    padding: var(--space-2) var(--space-3);
  }
  .actions {
    display: flex;
    gap: var(--space-2);
  }
  h3 {
    margin: 0;
    font-size: var(--text-lg);
  }
  p {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  ul {
    margin: 0;
    padding: 0;
    font-size: var(--text-sm);
    list-style: none;
  }
  .held {
    margin-left: var(--space-1);
    font-size: var(--text-xs);
    font-weight: 600;
    text-transform: uppercase;
    color: var(--positive);
  }
</style>
