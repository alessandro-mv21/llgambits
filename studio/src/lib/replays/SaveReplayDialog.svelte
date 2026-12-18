<script lang="ts">
  import { asApiError, type ApiError } from "../api/client";
  import Button from "../ui/Button.svelte";
  import Dialog from "../ui/Dialog.svelte";
  import TextField from "../ui/TextField.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import { defaultReplayName, saveReplay } from "./replays";

  interface Props {
    /** The battle to save, up to its cursor. */
    battle: { id: string; scenario: string; seed: number };
    /** The replay was saved: its name. */
    onsaved: (name: string) => void;
    /** The dialog was closed, without saving or after it did. */
    onclose: () => void;
  }

  let { battle, onsaved, onclose }: Props = $props();

  const uid = $props.id();
  let open = $state(true);
  // svelte-ignore state_referenced_locally
  let name = $state(defaultReplayName(battle.scenario, battle.seed));
  let busy = $state(false);
  let failure: ApiError | null = $state(null);
  /** Whether the server refused the name because a replay of it exists. */
  let clash = $state(false);

  const problem = $derived(
    /^[a-z0-9_]+$/.test(name)
      ? null
      : "Use lowercase letters, digits and underscores.",
  );

  async function send(replace: boolean) {
    if (problem !== null || busy) return;
    busy = true;
    failure = null;
    clash = false;
    try {
      await saveReplay(battle.id, name, replace);
      onsaved(name);
      open = false;
    } catch (error) {
      failure = asApiError(error);
      clash = failure.status === 409;
    } finally {
      busy = false;
    }
  }

  function submit(event: Event) {
    event.preventDefault();
    void send(false);
  }
</script>

<Dialog bind:open title="Save replay" {onclose}>
  <form id="{uid}-form" onsubmit={submit}>
    <TextField
      label="Name"
      bind:value={name}
      oninput={() => {
        clash = false;
        failure = null;
      }}
      error={problem ?? undefined}
      hint="The file will be replays/{name}.json"
      autocomplete="off"
      spellcheck={false}
    />
    {#if failure}<ErrorNotice error={failure} />{/if}
  </form>
  {#snippet actions()}
    <Button onclick={() => (open = false)}>Cancel</Button>
    {#if clash}
      <Button variant="primary" disabled={busy} onclick={() => void send(true)}>
        Replace
      </Button>
    {/if}
    <Button
      variant={clash ? "secondary" : "primary"}
      type="submit"
      form="{uid}-form"
      disabled={problem !== null || busy}
      disabledReason={problem ?? undefined}
    >
      Save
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
