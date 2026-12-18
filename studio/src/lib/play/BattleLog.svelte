<script lang="ts">
  import { tick } from "svelte";
  import Select from "../ui/Select.svelte";
  import type { EventView, UnitInBattle } from "./battle.svelte";
  import {
    cursorAfter,
    detailsOf,
    nestEvents,
    sectionsOf,
    type EventNode,
    type LogGroup,
  } from "./log";

  interface Props {
    /** The log of the battle at its cursor, one group for each command. */
    log: LogGroup[];
    /** Commands carried out; the group that ends there is marked. */
    cursor: number;
    /** The units of the battle, to name them and to filter by. */
    units: UnitInBattle[];
    /** The user asks to see the battle after this many commands. */
    ongoto: (index: number) => void;
    /** The user picks an event: the unit it happens to, else its cause. */
    onunit: (unit: string) => void;
  }

  let { log, cursor, units, ongoto, onunit }: Props = $props();

  let logOnly = $state(false);
  let unit = $state("");
  let kind = $state("");
  /** Numbers of the events whose data is open. */
  let open: number[] = $state([]);
  let scroller: HTMLElement | undefined = $state();

  const names = $derived(new Map(units.map((u) => [u.id, u.name])));
  const nameOf = (id: string | null) => (id ? (names.get(id) ?? id) : null);
  const sections = $derived(sectionsOf(log));
  const filter = $derived({
    logOnly,
    unit: unit === "" ? null : unit,
    kind: kind === "" ? null : kind,
  });
  const kinds = $derived(
    [...new Set(log.flatMap((g) => g.events.map((e) => e.kind)))]
      .sort()
      .map((value) => ({ value, label: value.replaceAll("_", " ") })),
  );

  // The newest command is the one to read, so the log follows it.
  $effect(() => {
    void log.length;
    void tick().then(() => {
      if (scroller) scroller.scrollTop = scroller.scrollHeight;
    });
  });

  function pick(event: EventView) {
    open = open.includes(event.n)
      ? open.filter((n) => n !== event.n)
      : [...open, event.n];
    const who = event.subject ?? event.cause;
    if (who !== null) onunit(who);
  }
</script>

{#snippet nodes(list: EventNode[])}
  <ul>
    {#each list as node (node.event.n)}
      {@const event = node.event}
      <li class:log-only={event.log_only}>
        <button
          type="button"
          class="event"
          aria-expanded={open.includes(event.n)}
          onclick={() => pick(event)}
        >
          {event.text}
        </button>
        {#if open.includes(event.n)}
          <dl>
            {#each detailsOf(event) as [key, value] (key)}
              <dt>{key}</dt>
              <dd>{value}</dd>
            {/each}
          </dl>
        {/if}
        {#if node.children.length > 0}{@render nodes(node.children)}{/if}
      </li>
    {/each}
  </ul>
{/snippet}

<div class="log">
  <div class="filters">
    <label class="check">
      <input type="checkbox" bind:checked={logOnly} />
      Show log-only events
    </label>
    <Select
      label="Unit"
      bind:value={unit}
      options={[
        { value: "", label: "All units" },
        ...units.map((u) => ({ value: u.id, label: u.name })),
      ]}
    />
    <Select
      label="Event kind"
      bind:value={kind}
      options={[{ value: "", label: "All kinds" }, ...kinds]}
    />
  </div>
  <div class="scroll" bind:this={scroller}>
    {#each sections as section, i (i)}
      <section>
        {#if section.turn}
          <h3>
            Turn {section.turn.number}
            {#if section.turn.unit}· {nameOf(section.turn.unit)}{/if}
            {#if section.turn.extra}<span class="extra">extra</span>{/if}
          </h3>
        {/if}
        {#each section.groups as group (group.index)}
          <div class="group">
            <button
              type="button"
              class="command"
              aria-current={cursorAfter(group) === cursor ? "step" : undefined}
              onclick={() => ongoto(cursorAfter(group))}
            >
              {group.label}
              {#if group.unit}<span class="by">{nameOf(group.unit)}</span>{/if}
            </button>
            {@render nodes(nestEvents(group.events, filter))}
          </div>
        {/each}
      </section>
    {/each}
  </div>
</div>

<style>
  .log {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
  }
  .filters {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: var(--space-3);
    padding: var(--space-1) var(--space-3);
    border-bottom: var(--rule-width) solid var(--rule);
  }
  .check {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    min-height: 32px;
    font-size: var(--text-sm);
  }
  .scroll {
    flex: 1;
    min-height: 0;
    padding: var(--space-1) var(--space-3);
    overflow: auto;
    font-size: var(--text-sm);
  }
  h3 {
    margin: var(--space-2) 0 0;
    font-family: var(--font-sans);
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  .extra {
    color: var(--accent);
  }
  .group {
    padding-left: var(--space-2);
  }
  button {
    padding: 0 var(--space-1);
    font: inherit;
    color: inherit;
    text-align: left;
    background: transparent;
    border: var(--rule-width) solid transparent;
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  button:hover {
    background: var(--sunken);
  }
  .command {
    font-weight: 600;
  }
  .command[aria-current="step"] {
    border-color: var(--accent);
  }
  .by {
    font-weight: 400;
    color: var(--ink-muted);
  }
  ul {
    margin: 0;
    padding-left: var(--space-4);
    list-style: none;
  }
  .log-only > .event {
    font-style: italic;
    color: var(--ink-muted);
  }
  dl {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: 0 var(--space-3);
    margin: 0 0 0 var(--space-3);
    font-family: var(--font-mono);
    font-size: var(--text-xs);
  }
  dt {
    color: var(--ink-muted);
  }
  dd {
    margin: 0;
    overflow-wrap: anywhere;
  }
</style>
