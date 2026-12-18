<script lang="ts">
  import { asApiError, type ApiError } from "../api/client";
  import { isKind, kindLabel } from "../kinds";
  import {
    PRESENTATION_FILE,
    type Tab,
    type TabRef,
  } from "../state/tabs.svelte";
  import Button from "../ui/Button.svelte";
  import Dialog from "../ui/Dialog.svelte";
  import TextField from "../ui/TextField.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import {
    idProblem,
    renamedTabs,
    idsOf,
    renameContent,
    type RenamePlan,
  } from "./operations.svelte";

  interface Props {
    /** The definition to rename. */
    ref: TabRef;
    /**
     * Saves what the open editors of the definition and of the presentation
     * have pending, so that the check sees the files as the designer sees
     * them; it throws, with the reason in words, when something stays unsaved.
     */
    flush: () => Promise<void>;
    /**
     * Renames the definition and updates the files the check listed, which
     * includes saving the open editors of all of them first; it throws, with
     * the reason in words, when it cannot.
     */
    rename: (newId: string, files: Tab[]) => Promise<void>;
    /** The dialog was closed. */
    onclose: () => void;
  }

  let { ref, flush, rename, onclose }: Props = $props();

  const uid = $props.id();
  // svelte-ignore state_referenced_locally
  const oldId = ref.id;
  let open = $state(true);
  let newId = $state(oldId);
  /** What the last check found, and the id it was for. */
  let plan: RenamePlan | null = $state(null);
  let planned = $state("");
  let busy = $state(false);
  let failure: ApiError | null = $state(null);

  const kind = $derived(isKind(ref.kind) ? ref.kind : null);
  const problem = $derived(
    newId === oldId || kind === null
      ? null
      : idProblem(newId, kind, idsOf(kind)),
  );
  const unchanged = $derived(newId === oldId);
  const cannotCheck = $derived(
    unchanged ? "Type another id first." : (problem ?? ""),
  );
  // Only the check of the id that is in the field counts.
  const checked = $derived(plan !== null && planned === newId);

  async function check() {
    if (cannotCheck !== "" || busy) return;
    await run(async () => {
      await flush();
      const found = await renameContent(ref, newId, false);
      plan = found;
      planned = newId;
    });
  }

  async function apply() {
    if (!checked || busy || plan === null) return;
    const files = renamedTabs(plan);
    await run(() => rename(newId, files));
  }

  async function run(work: () => Promise<void>) {
    busy = true;
    failure = null;
    try {
      await work();
    } catch (error) {
      failure = asApiError(error);
    } finally {
      busy = false;
    }
  }

  function submit(event: Event) {
    event.preventDefault();
    void (checked ? apply() : check());
  }
</script>

<Dialog bind:open title="Rename {kindLabel(ref.kind)} {oldId}" {onclose}>
  <form id="{uid}-form" onsubmit={submit}>
    <TextField
      label="New id"
      bind:value={newId}
      error={problem ?? undefined}
      hint="References to it in other files are updated too."
      autocomplete="off"
      spellcheck={false}
    />
    <div class="result" role="status">
      {#if plan && checked}
        {#if plan.files.length === 0 && !plan.presentation}
          <p>No other file refers to it.</p>
        {:else}
          <p>These files refer to it, and are updated:</p>
          <ul>
            {#each plan.files as file (file.path)}
              <li><code>{file.path}</code></li>
            {/each}
            {#if plan.presentation}<li>
                <code>{PRESENTATION_FILE}</code>
              </li>{/if}
          </ul>
        {/if}
        {#if plan.unreadable.length > 0 || plan.unreadable_presentation}
          <p>
            These files name nothing the studio can read, so they keep the old
            id:
          </p>
          <ul>
            {#each plan.unreadable as file (file.path)}
              <li><code>{file.path}</code></li>
            {/each}
            {#if plan.unreadable_presentation}
              <li><code>{PRESENTATION_FILE}</code></li>
            {/if}
          </ul>
        {/if}
      {/if}
    </div>
    {#if failure}<ErrorNotice error={failure} />{/if}
  </form>
  {#snippet actions()}
    <Button onclick={() => (open = false)}>Cancel</Button>
    <Button
      onclick={() => void check()}
      disabled={cannotCheck !== "" || busy}
      disabledReason={cannotCheck !== "" ? cannotCheck : undefined}
    >
      Check
    </Button>
    <Button
      variant="primary"
      onclick={() => void apply()}
      disabled={!checked || busy}
      disabledReason={!checked
        ? "Check first, to see what changes."
        : undefined}
    >
      Rename
    </Button>
  {/snippet}
</Dialog>

<style>
  form {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .result p {
    margin: 0 0 var(--space-1);
    font-size: var(--text-sm);
  }
  ul {
    margin: 0 0 var(--space-2);
    padding-left: var(--space-4);
    font-size: var(--text-sm);
  }
  code {
    font-size: var(--text-xs);
    overflow-wrap: anywhere;
  }
</style>
