<script lang="ts">
  import { battle, type BattleView, type StatView } from "./battle.svelte";
  import type { Selection } from "./targeting";

  interface Props {
    view: BattleView;
    selection: Selection;
  }

  let { view, selection }: Props = $props();

  const unit = $derived(
    selection.kind === "unit"
      ? view.state.units.find((candidate) => candidate.id === selection.unit)
      : undefined,
  );
  const cell = $derived(selection.kind === "cell" ? selection.cell : null);
  const nameOf = (id: string) =>
    view.state.units.find((candidate) => candidate.id === id)?.name ?? id;
  const plural = (n: number, word: string) =>
    `${n} ${word}${n === 1 ? "" : "s"}`;

  let stats = $state<StatView[]>([]);
  let expanded = $state<string[]>([]);

  // The statistics change with every command (statuses come and go): ask again
  // for each point of the history and each unit.
  $effect(() => {
    const id = unit?.id;
    void [view.id, view.cursor, view.total];
    if (id === undefined) {
      stats = [];
      return;
    }
    let current = true;
    void battle.stats(id).then((answer) => {
      if (current && answer) stats = answer;
    });
    return () => {
      current = false;
    };
  });

  function toggle(name: string) {
    expanded = expanded.includes(name)
      ? expanded.filter((entry) => entry !== name)
      : [...expanded, name];
  }

  const zonesHere = $derived(
    cell
      ? view.state.zones.filter(
          (zone) => zone.cell[0] === cell[0] && zone.cell[1] === cell[1],
        )
      : [],
  );
  const board = $derived(view.state.board);
</script>

<!-- What a definition does, told by the engine, then its author's note. -->
{#snippet about(entry: { summary: string; description: string })}
  {#if entry.summary}<p class="about">{entry.summary}</p>{/if}
  {#if entry.description}<p class="about note-of-author">
      {entry.description}
    </p>{/if}
{/snippet}

{#snippet described(
  title: string,
  entries: { id: string; name: string; summary: string; description: string }[],
)}
  {#if entries.length > 0}
    <h3>{title}</h3>
    <ul aria-label={title}>
      {#each entries as entry, i (i)}
        <li aria-label={entry.name}>
          <strong>{entry.name}</strong>
          {@render about(entry)}
        </li>
      {/each}
    </ul>
  {/if}
{/snippet}

<section aria-label="Details">
  {#if unit}
    <h2>{unit.name}</h2>
    <p class="note">
      {unit.team}{unit.status === "on_field" ? "" : `, ${unit.status}`}
    </p>
    <p>{unit.hp}/{unit.max_hp} HP</p>
    {#if unit.charging}<p>Charging {unit.charging.name}</p>{/if}
    {#if Object.keys(unit.resources).length > 0}
      <h3>Resources</h3>
      <ul>
        {#each Object.entries(unit.resources) as [id, resource] (id)}
          <li>{id} {resource.value}/{resource.max}</li>
        {/each}
      </ul>
    {/if}
    {#if unit.statuses.length > 0}
      <h3>Statuses</h3>
      <ul aria-label="Statuses">
        {#each unit.statuses as status, i (i)}
          <li aria-label={status.name}>
            <strong>{status.name}</strong>
            <span class="note">
              {[
                status.turns === null ? null : plural(status.turns, "turn"),
                status.charges === null
                  ? null
                  : plural(status.charges, "charge"),
                status.source === null ? null : `from ${nameOf(status.source)}`,
              ]
                .filter((part) => part !== null)
                .join(", ")}
            </span>
            {@render about(status)}
          </li>
        {/each}
      </ul>
    {/if}
    {@render described("Skills", unit.skills)}
    {@render described("Passives", unit.passives)}
    {#if stats.length > 0}
      <h3>Statistics</h3>
      <ul aria-label="Statistics">
        {#each stats as stat (stat.name)}
          {@const open = expanded.includes(stat.name)}
          <li>
            <button
              type="button"
              class="stat"
              aria-expanded={open}
              onclick={() => toggle(stat.name)}
            >
              <span>{stat.name}</span>
              <span>{stat.value}</span>
            </button>
            {#if open}
              <ul class="parts">
                <li>Base {stat.base}</li>
                {#each stat.parts as part, i (i)}
                  <li>{part.name}: {part.text}</li>
                {/each}
                {#if stat.unlimited !== stat.value}
                  <li>Limited from {stat.unlimited}</li>
                {/if}
              </ul>
            {/if}
          </li>
        {/each}
      </ul>
    {/if}
  {:else if cell}
    <h2>Cell {cell[0]}, {cell[1]}</h2>
    <p>Elevation {board?.elevation?.[cell[1]]?.[cell[0]] ?? 0}</p>
    {#if board?.obstacles?.some(([x, y]) => x === cell[0] && y === cell[1])}
      <p>Obstacle</p>
    {/if}
    {#if zonesHere.length > 0}
      <h3>Zones</h3>
      <ul>
        {#each zonesHere as zone, i (i)}
          <li>
            {zone.name}
            <span class="note">
              {zone.turns === null ? "stays" : plural(zone.turns, "turn")}
              {zone.source ? `, from ${nameOf(zone.source)}` : ""}
            </span>
          </li>
        {/each}
      </ul>
    {/if}
  {:else}
    <p class="note">Select a unit or a cell to see its details.</p>
  {/if}
</section>

<style>
  section {
    padding: var(--space-2) var(--space-3);
    font-size: var(--text-sm);
  }
  h2 {
    margin: 0;
    font-size: var(--text-md);
  }
  h3 {
    margin: var(--space-2) 0 var(--space-1);
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  p {
    margin: 0;
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .note {
    color: var(--ink-muted);
  }
  .about {
    color: var(--ink-muted);
  }
  li:has(.about) {
    margin-bottom: var(--space-1);
  }
  .note-of-author {
    font-style: italic;
  }
  .stat {
    display: flex;
    justify-content: space-between;
    width: 100%;
    padding: 0 var(--space-1);
    font: inherit;
    color: inherit;
    cursor: pointer;
    background: transparent;
    border: none;
    border-radius: var(--radius-sm);
  }
  .stat:hover {
    background: var(--sunken);
  }
  .parts {
    padding-left: var(--space-3);
    color: var(--ink-muted);
  }
</style>
