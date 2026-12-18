<script lang="ts">
  import Hourglass from "@lucide/svelte/icons/hourglass";
  import type { Team } from "../content/types";
  import Token from "../presentation/Token.svelte";
  import type { BattleView } from "./battle.svelte";
  import type { DrawnUnit } from "./draw";

  interface Props {
    view: BattleView;
    /** The units of the battle as they are drawn, to find the one of each turn. */
    units: DrawnUnit[];
    teamColours: Record<Team, string>;
  }

  let { view, units, teamColours }: Props = $props();

  /** A turn, or a skill being charged, in the strip. */
  interface Entry {
    unit: DrawnUnit;
    /** Name of the skill the unit is charging; null for a turn. */
    charge: string | null;
    extra: boolean;
    current: boolean;
  }

  const byId = $derived(new Map(units.map((drawn) => [drawn.unit.id, drawn])));
  const turn = $derived(view.state.turn);

  /** The turn in progress, then the forecast of the server, which the studio does not redo. */
  const entries: Entry[] = $derived.by(() => {
    const result: Entry[] = [];
    const now = turn ? byId.get(turn.unit) : undefined;
    if (turn && now) {
      result.push({
        unit: now,
        charge: null,
        extra: turn.extra,
        current: true,
      });
    }
    for (const coming of view.forecast) {
      const unit = byId.get(coming.unit);
      if (!unit) continue;
      const skill = coming.charge_skill;
      result.push({
        unit,
        // A unit charges one skill at a time, so its charge has the name.
        charge:
          skill === null
            ? null
            : unit.unit.charging?.skill === skill
              ? unit.unit.charging.name
              : skill,
        extra: false,
        current: false,
      });
    }
    return result;
  });
</script>

<div class="strip">
  {#if turn}
    <ol aria-label="Turn order">
      {#each entries as entry, i (i)}
        <li
          class:current={entry.current}
          class:charge={entry.charge !== null}
          aria-current={entry.current ? "true" : undefined}
        >
          <span aria-hidden="true">
            <Token
              look={entry.unit.look}
              team={entry.unit.unit.team}
              {teamColours}
              size={28}
              label={entry.unit.label}
              ko={entry.unit.ko}
            />
          </span>
          {#if entry.charge !== null}
            <Hourglass size={14} aria-hidden="true" />
            <span class="skill">{entry.charge}</span>
          {/if}
          <span class="name">{entry.unit.unit.name}</span>
          {#if entry.extra}<span class="extra">extra</span>{/if}
        </li>
      {/each}
    </ol>
  {:else}
    <p class="over">The battle is over.</p>
  {/if}
  <p class="count">
    Turn {view.state.battle_turns} of {view.state.turn_limit}
  </p>
</div>

<style>
  .strip {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    padding: var(--space-2) var(--space-3);
    border-bottom: var(--rule-width) solid var(--rule);
  }
  ol {
    display: flex;
    flex: 1;
    gap: var(--space-2);
    min-width: 0;
    margin: 0;
    padding: var(--space-1) 0;
    overflow-x: auto;
    list-style: none;
  }
  li {
    display: inline-flex;
    flex: none;
    align-items: center;
    gap: var(--space-1);
    padding: var(--space-1) var(--space-2);
    font-size: var(--text-sm);
    color: var(--ink-muted);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  li.current {
    color: var(--ink);
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  li.charge {
    border-style: dashed;
  }
  .skill {
    font-weight: 600;
    color: var(--ink);
  }
  .extra {
    font-size: var(--text-xs);
    font-weight: 600;
    text-transform: uppercase;
    color: var(--accent);
  }
  .count,
  .over {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .over {
    flex: 1;
  }
  .count {
    flex: none;
  }
</style>
