<script lang="ts">
  import { asApiError, ApiError } from "../api/client";
  import { kindLabel } from "../kinds";
  import { displayName, project } from "../state/project.svelte";
  import { tabKey, type TabRef } from "../state/tabs.svelte";
  import Button from "../ui/Button.svelte";
  import Dialog from "../ui/Dialog.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import { ContentLoader } from "./content.svelte";
  import { deleteContent, usersOf } from "./operations.svelte";

  interface Props {
    /** The definition to delete. */
    ref: TabRef;
    /**
     * Saves what an open editor of the definition has pending, so that the
     * trash keeps it; it throws, with the reason in words, when something
     * stays unsaved.
     */
    flush: () => Promise<void>;
    /** The definition is in the trash, as the file `entry`. */
    ondeleted: (ref: TabRef, entry: string) => void;
    /** A user of the definition was picked: open it. */
    onopen: (ref: TabRef) => void;
    /** The dialog was closed. */
    onclose: () => void;
  }

  let { ref, flush, ondeleted, onopen, onclose }: Props = $props();

  let open = $state(true);
  let busy = $state(false);
  let failure: ApiError | null = $state(null);
  /** The users the server named when it refused; they win over the view's. */
  let refusedFor: TabRef[] | null = $state(null);

  const loader = new ContentLoader();
  $effect(() => {
    void loader.load(ref);
  });

  const users = $derived(
    refusedFor ?? loader.view?.used_by.map(({ kind, id }) => ({ kind, id })),
  );
  const entry = $derived(
    project.library.find((e) => tabKey(e) === tabKey(ref)),
  );
  const name = $derived(entry ? displayName(entry) : ref.id);
  const nameOf = (user: TabRef) => {
    const found = project.library.find((e) => tabKey(e) === tabKey(user));
    return found ? displayName(found) : user.id;
  };

  async function remove() {
    if (busy) return;
    busy = true;
    failure = null;
    try {
      await flush();
      const deleted = await deleteContent(ref);
      ondeleted(ref, deleted.entry);
    } catch (error) {
      const found = asApiError(error);
      const refusing = found.status === 409 ? usersOf(found) : [];
      if (refusing.length > 0) refusedFor = refusing;
      else failure = found;
    } finally {
      busy = false;
    }
  }
</script>

<Dialog
  bind:open
  title="Delete {kindLabel(ref.kind)} {name}"
  autofocus="footer button"
  {onclose}
>
  {#if users && users.length > 0}
    <p>
      {name} is used by {users.length}
      {users.length === 1 ? "content" : "contents"}, so it cannot be deleted.
      Change them first:
    </p>
    <ul>
      {#each users as user (tabKey(user))}
        <li>
          <button type="button" class="link" onclick={() => onopen(user)}>
            {nameOf(user)}
            <span class="kind">{kindLabel(user.kind)}</span>
          </button>
        </li>
      {/each}
    </ul>
  {:else if users}
    <p>
      Delete {kindLabel(ref.kind)}
      <strong>{name}</strong>? It moves to the trash, where it can be restored.
    </p>
  {:else if loader.error}
    <ErrorNotice error={loader.error} onretry={() => void loader.load(ref)} />
  {:else}
    <p class="quiet" role="status">Looking for what uses it…</p>
  {/if}
  {#if failure}<ErrorNotice error={failure} />{/if}
  {#snippet actions()}
    <Button onclick={() => (open = false)}>
      {users && users.length > 0 ? "Close" : "Cancel"}
    </Button>
    {#if !users || users.length === 0}
      <Button
        variant="primary"
        onclick={() => void remove()}
        disabled={users === undefined || busy}
        disabledReason={users === undefined
          ? "Waiting to know what uses it."
          : undefined}
      >
        Delete
      </Button>
    {/if}
  {/snippet}
</Dialog>

<style>
  p {
    margin: 0 0 var(--space-2);
    font-size: var(--text-sm);
  }
  .quiet {
    color: var(--ink-muted);
  }
  ul {
    margin: 0;
    padding-left: var(--space-4);
    font-size: var(--text-sm);
  }
  .link {
    padding: 0;
    font: inherit;
    color: var(--accent);
    background: none;
    border: 0;
    cursor: pointer;
    text-decoration: underline;
  }
  .kind {
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
</style>
