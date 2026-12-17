<script lang="ts">
  import { asApiError, type ApiError } from "../api/client";
  import { kindLabel, type Kind } from "../kinds";
  import type { TabRef } from "../state/tabs.svelte";
  import Button from "../ui/Button.svelte";
  import Dialog from "../ui/Dialog.svelte";
  import TextField from "../ui/TextField.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import {
    createContent,
    idProblem,
    idsOf,
    suggestId,
  } from "./operations.svelte";

  interface Props {
    /** The kind of content to create. */
    kind: Kind;
    /** The definition was created. */
    oncreated: (ref: TabRef) => void;
    /** The dialog was closed, without creating anything or after it did. */
    onclose: () => void;
  }

  let { kind, oncreated, onclose }: Props = $props();

  const uid = $props.id();
  let open = $state(true);
  let name = $state("");
  /** What the designer typed in the id field; it counts once they did. */
  let typedId = $state("");
  let typed = $state(false);
  let busy = $state(false);
  let failure: ApiError | null = $state(null);

  // The id the server would give; the designer can write another.
  const id = $derived(typed ? typedId : suggestId(name, idsOf(kind)));
  const problem = $derived(idProblem(id, kind, idsOf(kind)));
  const blocked = $derived(
    name.trim() === "" ? "Type a name first." : (problem ?? ""),
  );

  async function submit(event: Event) {
    event.preventDefault();
    if (blocked !== "" || busy) return;
    busy = true;
    failure = null;
    try {
      const view = await createContent(kind, name.trim(), id);
      oncreated({ kind, id: view.id });
    } catch (error) {
      failure = asApiError(error);
    } finally {
      busy = false;
    }
  }
</script>

<Dialog bind:open title="New {kindLabel(kind)}" {onclose}>
  <form id="{uid}-form" onsubmit={submit}>
    <TextField
      label="Name"
      bind:value={name}
      autocomplete="off"
      spellcheck={false}
    />
    <TextField
      label="Id"
      value={id}
      oninput={(event) => {
        typedId = event.currentTarget.value;
        typed = true;
      }}
      error={problem ?? undefined}
      hint="The file will be content/{kind}/{id}.json"
      autocomplete="off"
      spellcheck={false}
    />
    {#if failure}<ErrorNotice error={failure} />{/if}
  </form>
  {#snippet actions()}
    <Button onclick={() => (open = false)}>Cancel</Button>
    <Button
      variant="primary"
      type="submit"
      form="{uid}-form"
      disabled={blocked !== "" || busy}
      disabledReason={blocked !== "" ? blocked : undefined}
    >
      Create
    </Button>
  {/snippet}
</Dialog>

<style>
  form {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
</style>
