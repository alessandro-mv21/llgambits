<script lang="ts">
  import { untrack } from "svelte";
  import {
    battle,
    type BattleCommand,
    type BattleView,
    type Preview,
  } from "./battle.svelte";
  import type { Recipient } from "./targeting";

  interface Props {
    view: BattleView;
    /** The command hovered, which the preview is of; none shows no preview. */
    command: BattleCommand | null;
    /** The units the command would act on, which the plan knows before the server answers. */
    recipients: Recipient[];
    /** Milliseconds the command stays the same before the server is asked. */
    delay?: number;
  }

  let { view, command, recipients, delay = 150 }: Props = $props();

  /** The command and the point of the history it was asked at: a preview means nothing for another. */
  const key = $derived(
    command
      ? `${view.id}:${view.cursor}:${view.total}:${JSON.stringify(command)}`
      : null,
  );
  let answer = $state<{ key: string; preview: Preview } | null>(null);
  const preview = $derived(
    answer && answer.key === key ? answer.preview : null,
  );

  $effect(() => {
    const asked = key;
    const hovered = untrack(() => command);
    if (asked === null || hovered === null) return;
    const timer = setTimeout(async () => {
      const result = await battle.preview(hovered);
      // The pointer may have moved on while the server worked.
      if (result && asked === untrack(() => key)) {
        answer = { key: asked, preview: result };
      }
    }, delay);
    return () => clearTimeout(timer);
  });

  const names = $derived(
    new Map(view.state.units.map((unit) => [unit.id, unit.name])),
  );
  const nameOf = (id: string) => names.get(id) ?? id;

  /** The hit points each unit would have, for the units that would change. */
  const changes = $derived.by(() => {
    if (!preview) return [];
    const before = new Map(view.state.units.map((unit) => [unit.id, unit]));
    return preview.units.flatMap((after) => {
      const was = before.get(after.id);
      return was && was.hp !== after.hp
        ? [
            {
              id: after.id,
              text: `${after.name} ${was.hp} → ${after.hp} HP (${after.hp > was.hp ? "+" : "-"}${Math.abs(after.hp - was.hp)})${after.status === "ko" && was.status !== "ko" ? ", KO" : ""}`,
            },
          ]
        : [];
    });
  });

  /** Each hit once: the event that announces it, or says it was dodged, carries its chances. */
  const hits = $derived(
    (preview?.events ?? []).filter(
      (event) =>
        event.hit !== null &&
        (event.kind === "hit_incoming" || event.kind === "hit_evaded"),
    ),
  );

  function chances(hit: NonNullable<(typeof hits)[number]["hit"]>): string {
    return [
      hit.dodge_chance === null ? null : `${hit.dodge_chance}% dodge`,
      hit.crit_chance === null ? null : `${hit.crit_chance}% crit`,
    ]
      .filter((part) => part !== null)
      .join(", ");
  }
</script>

<section aria-label="Preview">
  <h2>Preview</h2>
  {#if command === null}
    <p class="note">Choose a command and hover an aim to see what it does.</p>
  {:else}
    {#if recipients.length > 0}
      <h3>Recipients</h3>
      <ul>
        {#each recipients as recipient (recipient.unit)}
          <li>
            {nameOf(recipient.unit)}{recipient.direction
              ? ` (${recipient.direction})`
              : ""}
          </li>
        {/each}
      </ul>
    {/if}
    {#if preview === null}
      <p class="note">Working it out…</p>
    {:else}
      <h3>Hit points</h3>
      {#if changes.length === 0}
        <p class="note">No change in hit points.</p>
      {:else}
        <ul>
          {#each changes as change (change.id)}
            <li>{change.text}</li>
          {/each}
        </ul>
      {/if}
      {#if hits.length > 0}
        <h3>Hits</h3>
        <ul>
          {#each hits as event (event.n)}
            <li>
              <span>{event.text}</span>
              {#if event.hit}<span class="note">{chances(event.hit)}</span>{/if}
            </li>
          {/each}
        </ul>
      {/if}
    {/if}
  {/if}
</section>

<style>
  section {
    padding: var(--space-2) var(--space-3);
    font-size: var(--text-sm);
  }
  h2 {
    margin: 0 0 var(--space-1);
    font-size: var(--text-md);
  }
  h3 {
    margin: var(--space-2) 0 var(--space-1);
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    display: flex;
    flex-direction: column;
  }
  .note {
    margin: 0;
    color: var(--ink-muted);
  }
</style>
