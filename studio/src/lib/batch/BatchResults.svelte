<script lang="ts">
  import Button from "../ui/Button.svelte";
  import { REASONS, RESULTS } from "../play/outcome";
  import type { BatchView } from "./batch.svelte";

  interface Props {
    view: BatchView;
    /** Address of the JSON file of the batch. */
    exportUrl: string | null;
    /** The user asks to open the battle of a seed in Play. */
    onopen: (seed: number) => void;
  }

  let { view, exportUrl, onopen }: Props = $props();

  const summary = $derived(view.summary);
  const outcomes = [
    { key: "victory", colour: "var(--positive)" },
    { key: "draw", colour: "var(--ink-muted)" },
    { key: "defeat", colour: "var(--danger)" },
    { key: "interrupted", colour: "var(--border)" },
  ] as const;

  /** The unit ids in the order of the summary's names. */
  const units = $derived(Object.keys(summary.names));
  const skills = $derived(Object.keys(summary.damage_by_skill));
  const objectives = $derived(Object.keys(summary.objectives));

  const MAX_BARS = 20;
  const BAR = 14;
  const GAP = 3;
  const HEIGHT = 60;

  /**
   * The turn counts as bars: one for every number of turns from the least to
   * the most, or, when that range is wider than `MAX_BARS`, one for every few
   * numbers of turns, so that a draw at the turn limit does not stretch the chart.
   */
  const bars = $derived.by(() => {
    const turns = Object.keys(summary.turns.counts).map(Number);
    if (turns.length === 0) return [];
    const first = Math.min(...turns);
    const last = Math.max(...turns);
    const width = Math.ceil((last - first + 1) / MAX_BARS);
    return Array.from(
      { length: Math.ceil((last - first + 1) / width) },
      (_, i) => {
        const from = first + i * width;
        const to = Math.min(last, from + width - 1);
        let count = 0;
        for (let turn = from; turn <= to; turn++) {
          count += summary.turns.counts[turn] ?? 0;
        }
        return { from, to, count };
      },
    );
  });
  const tallest = $derived(Math.max(1, ...bars.map((bar) => bar.count)));
  const chartWidth = $derived(bars.length * (BAR + GAP));

  const amount = (value: number | undefined) => String(value ?? 0);
  const percent = (value: number) => `${value}%`;
</script>

<div class="results">
  <section aria-label="Results">
    <h3>Results</h3>
    <div class="bar" role="img" aria-label="Results in percent of the battles">
      {#each outcomes as { key, colour } (key)}
        {#if summary.results[key] > 0}
          <span
            style:width={percent(summary.results[key])}
            style:background={colour}
          ></span>
        {/if}
      {/each}
    </div>
    <ul class="legend">
      {#each outcomes as { key, colour } (key)}
        <li>
          <span class="swatch" style:background={colour}></span>
          {RESULTS[key]}
          {percent(summary.results[key])}
        </li>
      {/each}
    </ul>
  </section>

  <section aria-label="Turns">
    <h3>Turns</h3>
    <p class="mean">Mean {summary.turns.mean} turns per battle</p>
    {#if bars.length > 0}
      <svg
        role="img"
        aria-label="Battles by number of turns"
        width={chartWidth}
        height={HEIGHT + 16}
        viewBox="0 0 {chartWidth} {HEIGHT + 16}"
      >
        {#each bars as bar, i (bar.from)}
          {@const height = (bar.count / tallest) * HEIGHT}
          <rect
            x={i * (BAR + GAP)}
            y={HEIGHT - height}
            width={BAR}
            {height}
            fill="var(--info)"
          >
            <title>
              {bar.count}
              {bar.count === 1 ? "battle" : "battles"} of
              {bar.from === bar.to ? bar.from : `${bar.from} to ${bar.to}`} turns
            </title>
          </rect>
        {/each}
        <text x="0" y={HEIGHT + 12} class="axis">{bars[0]?.from}</text>
        <text
          x={chartWidth - GAP}
          y={HEIGHT + 12}
          text-anchor="end"
          class="axis"
        >
          {bars[bars.length - 1]?.to}
        </text>
      </svg>
    {/if}
  </section>

  <section aria-label="Units">
    <h3>Units</h3>
    <p class="note">Means per battle.</p>
    <table>
      <thead>
        <tr>
          <th>Unit</th>
          <th>Damage dealt</th>
          <th>Damage taken</th>
          <th>Knocked out</th>
        </tr>
      </thead>
      <tbody>
        {#each units as id (id)}
          <tr>
            <td>{summary.names[id]}</td>
            <td>{amount(summary.damage_dealt[id])}</td>
            <td>{amount(summary.damage_taken[id])}</td>
            <td>{amount(summary.kos[id])}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </section>

  <section aria-label="Skills">
    <h3>Damage by skill</h3>
    <p class="note">Mean damage per battle.</p>
    {#if skills.length === 0}
      <p class="note">No damage was dealt.</p>
    {:else}
      <table>
        <thead>
          <tr><th>Skill</th><th>Damage</th></tr>
        </thead>
        <tbody>
          {#each skills as id (id)}
            <tr>
              <td><code>{id}</code></td>
              <td>{amount(summary.damage_by_skill[id])}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}
  </section>

  <section aria-label="Objectives">
    <h3>Objectives reached</h3>
    {#if objectives.length === 0}
      <p class="note">No objective was reached.</p>
    {:else}
      <table>
        <thead>
          <tr><th>Objective</th><th>Battles</th></tr>
        </thead>
        <tbody>
          {#each objectives as id (id)}
            <tr>
              <td><code>{id}</code></td>
              <td>{summary.objectives[id]} of {view.done}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    {/if}
  </section>

  <section class="battles" aria-label="Battles">
    <div class="head">
      <h3>Battles</h3>
      {#if exportUrl}
        <a class="export" href={exportUrl} download>Export JSON</a>
      {/if}
    </div>
    <table>
      <thead>
        <tr>
          <th>Seed</th>
          <th>Result</th>
          <th>Reason</th>
          <th>Turns</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        {#each view.battles as row (row.seed)}
          <tr>
            <td>{row.seed}</td>
            <td>{RESULTS[row.result]}</td>
            <td>{REASONS[row.reason] ?? row.reason}</td>
            <td>{row.turns}</td>
            <td class="actions">
              <Button
                variant="quiet"
                aria-label="Open seed {row.seed}"
                onclick={() => onopen(row.seed)}
              >
                Open
              </Button>
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </section>
</div>

<style>
  .results {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr));
    gap: var(--space-4);
    align-items: start;
  }
  .battles {
    grid-column: 1 / -1;
  }
  h3 {
    margin: 0 0 var(--space-2);
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  .bar {
    display: flex;
    height: 14px;
    background: var(--sunken);
    border-radius: var(--radius-sm);
    overflow: hidden;
  }
  .legend {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-3);
    margin: var(--space-2) 0 0;
    padding: 0;
    list-style: none;
    font-size: var(--text-sm);
  }
  .swatch {
    display: inline-block;
    width: 0.6em;
    height: 0.6em;
    border-radius: 50%;
  }
  .mean,
  .note {
    margin: 0 0 var(--space-2);
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  svg {
    max-width: 100%;
    height: auto;
  }
  .axis {
    font-size: 10px;
    fill: var(--ink-muted);
  }
  .head {
    display: flex;
    gap: var(--space-3);
    align-items: baseline;
  }
  .export {
    font-size: var(--text-sm);
    color: var(--accent);
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--text-sm);
  }
  th {
    text-align: left;
    font-size: var(--text-xs);
    font-weight: 600;
    color: var(--ink-muted);
  }
  th,
  td {
    padding: var(--space-1) var(--space-3) var(--space-1) 0;
    border-bottom: var(--rule-width) solid var(--rule);
  }
  .actions {
    text-align: right;
  }
</style>
