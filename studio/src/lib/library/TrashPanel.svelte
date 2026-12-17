<script lang="ts">
  import { asApiError, type ApiError } from "../api/client";
  import { kindLabel } from "../kinds";
  import Button from "../ui/Button.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import { listTrash, type TrashEntry } from "./operations.svelte";

  interface Props {
    /** Revision of the project; the panel loads again when it changes. */
    revision: number;
    /** Restore this entry. */
    onrestore: (entry: TrashEntry) => void;
  }

  let { revision, onrestore }: Props = $props();

  /** The entries, newest first; null until the first answer. */
  let entries: TrashEntry[] | null = $state(null);
  let error: ApiError | null = $state(null);
  let call = 0;

  async function load() {
    const mine = ++call;
    try {
      const found = await listTrash();
      if (mine !== call) return;
      entries = found;
      error = null;
    } catch (failure) {
      if (mine === call) error = asApiError(failure);
    }
  }

  $effect(() => {
    void revision;
    void load();
  });

  const when = (iso: string) =>
    new Date(iso).toLocaleString(undefined, {
      dateStyle: "medium",
      timeStyle: "short",
    });
  const nameOf = (item: TrashEntry) => item.name ?? item.id;
</script>

{#if error}
  <ErrorNotice {error} onretry={() => void load()} />
{/if}
{#if entries !== null && entries.length === 0}
  <p class="none">The trash is empty.</p>
{:else if entries !== null}
  <table>
    <thead>
      <tr><th>Kind</th><th>Name</th><th>Deleted</th><th></th></tr>
    </thead>
    <tbody>
      {#each entries as item (item.entry)}
        <tr>
          <td>{kindLabel(item.kind)}</td>
          <td>
            {nameOf(item)}
            {#if item.name !== null}<code>{item.id}</code>{/if}
          </td>
          <td>
            <time datetime={item.deleted_at}>{when(item.deleted_at)}</time>
          </td>
          <td class="restore">
            <Button
              variant="quiet"
              aria-label="Restore {nameOf(item)}"
              onclick={() => onrestore(item)}
            >
              Restore
            </Button>
          </td>
        </tr>
      {/each}
    </tbody>
  </table>
{/if}

<style>
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: var(--text-sm);
  }
  th {
    text-align: left;
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  th,
  td {
    padding: var(--space-1) var(--space-3) var(--space-1) 0;
    vertical-align: middle;
    border-bottom: var(--rule-width) solid var(--rule);
  }
  code {
    margin-left: var(--space-2);
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  .restore {
    text-align: right;
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
