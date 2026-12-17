<script lang="ts">
  import type { EditorState } from "../editor/editor.svelte";
  import Token from "../presentation/Token.svelte";
  import type { Team } from "../content/types";
  import { useScene, type SceneUnit } from "./scene.svelte";

  interface Props {
    /** The editor of a scenario that has no board. */
    editor: EditorState;
  }

  let { editor }: Props = $props();

  const scene = useScene(() => editor);

  const rows: { team: Team; title: string }[] = [
    { team: "player", title: "Player" },
    { team: "opponent", title: "Opponent" },
  ];

  const field = (team: Team) =>
    scene.units.filter((unit) => unit.group === "units" && unit.team === team);
  const reserve = $derived(
    scene.units.filter((unit) => unit.group === "reserve"),
  );
</script>

{#snippet card(unit: SceneUnit)}
  <li>
    <button
      type="button"
      class="card"
      aria-pressed={editor.selected === unit.path}
      onclick={() => editor.select(unit.path)}
    >
      <span aria-hidden="true">
        <Token
          look={unit.look}
          team={unit.team}
          teamColours={scene.teamColours}
          size={40}
          label={unit.label}
        />
      </span>
      <span class="text">
        <span class="name">{unit.name}</span>
        {#if unit.model}<span class="model">{unit.model}</span>{/if}
      </span>
    </button>
  </li>
{/snippet}

<div class="cards">
  {#each rows as row (row.team)}
    {@const units = field(row.team)}
    <section aria-label={row.title}>
      <h3>{row.title}</h3>
      {#if units.length === 0}
        <p class="none">No {row.title.toLowerCase()} units.</p>
      {:else}
        <ul>
          {#each units as unit (unit.path)}{@render card(unit)}{/each}
        </ul>
      {/if}
    </section>
  {/each}
  {#if reserve.length > 0}
    <section aria-label="Reserve">
      <h3>Reserve</h3>
      <ul>
        {#each reserve as unit (unit.path)}{@render card(unit)}{/each}
      </ul>
    </section>
  {/if}
</div>

<style>
  .cards {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  h3 {
    margin: 0 0 var(--space-1);
    font-size: var(--text-md);
  }
  ul {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .card {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-width: 10rem;
    padding: var(--space-2);
    font: inherit;
    color: var(--ink);
    text-align: left;
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
    cursor: pointer;
  }
  .card:hover {
    border-color: var(--ink-muted);
  }
  .card[aria-pressed="true"] {
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  .text {
    display: flex;
    flex-direction: column;
  }
  .name {
    font-size: var(--text-sm);
    font-weight: 600;
  }
  .model {
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
</style>
