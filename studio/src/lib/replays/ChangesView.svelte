<script lang="ts">
  import { onMount } from "svelte";
  import { asApiError, type ApiError } from "../api/client";
  import Button from "../ui/Button.svelte";
  import { battle } from "../play/battle.svelte";
  import Dialog from "../ui/Dialog.svelte";
  import Notice from "../ui/Notice.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import {
    changesOf,
    discardChanges,
    keepPlaying,
    type Changes,
    type ChangesSource,
  } from "./replays";

  interface Props {
    /** What is played again on the current contents. */
    source: ChangesSource;
    /** The user kept the new battle: the Play screen takes it from here. */
    onplay: () => void;
    /** The view was closed, after keeping the battle or not. */
    onclose: () => void;
  }

  let { source, onplay, onclose }: Props = $props();

  let open = $state(true);
  let changes = $state<Changes | null>(null);
  let failure: ApiError | null = $state(null);
  /** Whether the new battle was taken; the server drops it otherwise. */
  let kept = false;
  let closed = false;

  onMount(async () => {
    try {
      const found = await changesOf(source);
      if (closed && !kept) void discardChanges(found);
      else changes = found;
    } catch (error) {
      failure = asApiError(error);
      // The Play screen says the battle is gone, and offers to start it again.
      if (failure.status === 404 && "battle" in source) {
        battle.markLost();
        open = false;
      }
    }
  });

  const nothing = $derived(
    changes !== null &&
      changes.refused === null &&
      changes.old_events.length === 0 &&
      changes.new_events.length === 0,
  );

  function keep() {
    if (changes === null) return;
    kept = true;
    keepPlaying(changes);
    onplay();
    open = false;
  }

  function closing() {
    closed = true;
    if (changes !== null && !kept) void discardChanges(changes);
    onclose();
  }
</script>

<Dialog bind:open wide title="Replay with changes" onclose={closing}>
  {#if failure}
    <ErrorNotice error={failure} />
  {:else if changes === null}
    <p class="note">Playing it again on the current content…</p>
  {:else}
    {#if nothing}
      <p>No differences</p>
    {:else}
      <h3>
        {changes.index === null
          ? "Start of the battle"
          : `Command ${changes.index + 1}`}
      </h3>
      {#if changes.refused !== null}
        <Notice>
          <p>The current content refuses this command: {changes.refused}</p>
        </Notice>
      {/if}
      <div class="columns">
        <section>
          <h4>Recorded content</h4>
          <ul aria-label="Recorded content">
            {#each changes.old_events as event (event.n)}
              <li>{event.text}</li>
            {/each}
          </ul>
        </section>
        <section>
          <h4>Current content</h4>
          <ul aria-label="Current content">
            {#each changes.new_events as event (event.n)}
              <li>{event.text}</li>
            {/each}
          </ul>
        </section>
      </div>
    {/if}
  {/if}
  {#snippet actions()}
    {#if changes !== null}
      <Button variant="primary" onclick={keep}>Keep playing</Button>
    {/if}
  {/snippet}
</Dialog>

<style>
  p {
    margin: 0;
  }
  .note {
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  h3 {
    margin: 0 0 var(--space-2);
    font-size: var(--text-md);
  }
  h4 {
    margin: 0 0 var(--space-1);
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  .columns {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--space-4);
    margin-top: var(--space-2);
  }
  ul {
    margin: 0;
    padding: 0;
    font-size: var(--text-sm);
    list-style: none;
  }
  li {
    padding: var(--space-1) 0;
    border-bottom: var(--rule-width) solid var(--rule);
  }
</style>
