<script lang="ts">
  import type { Team } from "../content/types";
  import Badge from "../presentation/Badge.svelte";
  import Token from "../presentation/Token.svelte";
  import type { Float } from "./animation";
  import type { DrawnUnit } from "./draw";

  interface Props {
    units: DrawnUnit[];
    teamColours: Record<Team, string>;
    /** Ids of the units a chosen skill can be aimed at: their rows are marked. */
    aims?: string[];
    /** Id of the unit selected for the details. */
    selected?: string | null;
    /** The name of a unit is pressed: it is selected, or aimed at. Without it, names are plain text. */
    onpick?: (unit: string) => void;
    /** The pointer or the focus is on the name of a unit, or leaves it. */
    onhover?: (unit: string | null) => void;
    /** The units that flash, by id, with the milliseconds it lasts. */
    flashes?: Map<string, number>;
    /** Numbers rising over units. */
    floats?: Float[];
  }

  let {
    units,
    teamColours,
    aims = [],
    selected = null,
    onpick,
    onhover,
    flashes = new Map(),
    floats = [],
  }: Props = $props();

  const TEAMS: { team: Team; title: string }[] = [
    { team: "player", title: "Player" },
    { team: "opponent", title: "Opponent" },
  ];

  const OUT: Record<string, string> = {
    ko: "KO",
    exited: "Left the battle",
    reserve: "In reserve",
  };

  const plural = (n: number, word: string) =>
    `${n} ${word}${n === 1 ? "" : "s"}`;
</script>

<div class="units">
  {#each TEAMS as { team, title } (team)}
    {@const members = units.filter((drawn) => drawn.unit.team === team)}
    {#if members.length > 0}
      <section>
        <h3>{title}</h3>
        <ul aria-label={title}>
          {#each members as drawn (drawn.unit.id)}
            {@const unit = drawn.unit}
            <li
              aria-label={drawn.label}
              aria-current={drawn.active ? "true" : undefined}
              class:active={drawn.active}
              class:aim={aims.includes(unit.id)}
              class:selected={selected === unit.id}
              class:flash={flashes.has(unit.id)}
              style:--flash="{flashes.get(unit.id) ?? 0}ms"
            >
              <span aria-hidden="true">
                <Token
                  look={drawn.look}
                  team={unit.team}
                  {teamColours}
                  facing={unit.facing}
                  size={36}
                  label={drawn.label}
                  ko={drawn.ko}
                  charging={drawn.charging}
                  active={drawn.active}
                />
              </span>
              <div class="body">
                <div class="head">
                  {#if onpick}
                    <button
                      type="button"
                      class="pick"
                      aria-pressed={selected === unit.id}
                      onclick={() => onpick(unit.id)}
                      onpointerenter={() => onhover?.(unit.id)}
                      onpointerleave={() => onhover?.(null)}
                      onfocus={() => onhover?.(unit.id)}
                      onblur={() => onhover?.(null)}
                    >
                      {unit.name}
                    </button>
                  {:else}
                    <strong>{unit.name}</strong>
                  {/if}
                  {#if OUT[unit.status]}
                    <span class="out">{OUT[unit.status]}</span>
                  {/if}
                  {#each floats.filter((float) => float.unit === unit.id) as float (float.id)}
                    <span
                      class="float"
                      data-tone={float.tone}
                      style:--float="{float.duration}ms"
                      aria-hidden="true"
                    >
                      {float.text}
                    </span>
                  {/each}
                </div>
                <div class="hp">
                  <div
                    class="bar"
                    role="meter"
                    aria-label="Hit points"
                    aria-valuemin={0}
                    aria-valuemax={drawn.hp.max}
                    aria-valuenow={drawn.hp.value}
                  >
                    <span
                      style:width="{drawn.hp.max > 0
                        ? Math.min(100, (100 * drawn.hp.value) / drawn.hp.max)
                        : 0}%"
                    ></span>
                  </div>
                  <span>{drawn.hp.value}/{drawn.hp.max}</span>
                </div>
                {#if Object.keys(unit.resources).length > 0}
                  <ul class="resources" aria-label="Resources">
                    {#each Object.entries(unit.resources) as [id, resource] (id)}
                      <li>{id} {resource.value}/{resource.max}</li>
                    {/each}
                  </ul>
                {/if}
                {#if unit.statuses.length > 0}
                  <ul class="statuses" aria-label="Statuses">
                    {#each unit.statuses as status, i (i)}
                      <li>
                        <Badge look={drawn.badges[i].look} />
                        <span>{status.name}</span>
                        {#if status.turns !== null}
                          <span class="note">
                            {plural(status.turns, "turn")}
                          </span>
                        {/if}
                        {#if status.charges !== null}
                          <span class="note">
                            {plural(status.charges, "charge")}
                          </span>
                        {/if}
                      </li>
                    {/each}
                  </ul>
                {/if}
                {#if unit.charging}
                  <p class="charging">Charging {unit.charging.name}</p>
                {/if}
              </div>
            </li>
          {/each}
        </ul>
      </section>
    {/if}
  {/each}
</div>

<style>
  .units {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(18rem, 1fr));
    gap: var(--space-4);
    align-content: start;
    height: 100%;
    padding: var(--space-2) var(--space-3);
    overflow: auto;
  }
  h3 {
    margin: 0 0 var(--space-2);
    font-size: var(--text-md);
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  section > ul {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  section > ul > li {
    display: flex;
    gap: var(--space-3);
    padding: var(--space-1) var(--space-3);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  li.active {
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  li.aim {
    border-color: var(--accent);
    border-style: dashed;
  }
  li.selected {
    background: var(--sunken);
  }
  .pick {
    padding: 0;
    font: inherit;
    font-weight: 700;
    color: inherit;
    cursor: pointer;
    background: transparent;
    border: none;
  }
  .pick:hover {
    text-decoration: underline;
  }
  .body {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: var(--space-1);
    min-width: 0;
    font-size: var(--text-sm);
  }
  .head {
    display: flex;
    align-items: baseline;
    gap: var(--space-2);
  }
  li.flash {
    animation: flash var(--flash) ease-out;
  }
  @keyframes flash {
    0%,
    40% {
      background: color-mix(in srgb, var(--danger) 35%, var(--surface));
    }
  }
  .float {
    margin-left: auto;
    font-weight: 700;
    animation: rise var(--float) ease-out forwards;
  }
  .float[data-tone="damage"] {
    color: var(--danger);
  }
  .float[data-tone="heal"] {
    color: var(--positive);
  }
  .float[data-tone="miss"] {
    color: var(--ink-muted);
  }
  @keyframes rise {
    70% {
      opacity: 1;
    }
    to {
      opacity: 0;
    }
  }
  .out {
    font-size: var(--text-xs);
    font-weight: 600;
    text-transform: uppercase;
    color: var(--danger);
  }
  .hp {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  .bar {
    flex: 1;
    height: 8px;
    overflow: hidden;
    background: var(--sunken);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-sm);
  }
  .bar span {
    display: block;
    height: 100%;
    background: var(--positive);
  }
  .resources,
  .statuses {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-3);
  }
  .statuses li {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
  }
  .note,
  .resources {
    color: var(--ink-muted);
  }
  .charging {
    margin: 0;
  }
</style>
