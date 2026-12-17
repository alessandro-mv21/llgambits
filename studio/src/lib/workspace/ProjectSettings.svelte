<script lang="ts">
  import { asApiError, type ApiError } from "../api/client";
  import TeamColours from "../presentation/TeamColours.svelte";
  import { project } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import Dialog from "../ui/Dialog.svelte";
  import TextField from "../ui/TextField.svelte";
  import ErrorNotice from "./ErrorNotice.svelte";

  interface Props {
    /** The dialog was closed. */
    onclose: () => void;
  }

  let { onclose }: Props = $props();

  const uid = $props.id();
  // The fields start from the project as it is when the dialog opens.
  const known = project.summary;
  let open = $state(true);
  let name = $state(known?.name ?? "");
  let seed = $state(String(known?.seed ?? 0));
  let colours = $state(
    known?.team_colours ?? { player: "#2f7fd0", opponent: "#d4552f" },
  );
  let busy = $state(false);
  let failure: ApiError | null = $state(null);

  const nameProblem = $derived(
    name.trim() === ""
      ? "Give the project a name."
      : name.trim().length > 80
        ? "Use at most 80 characters."
        : null,
  );
  const seedProblem = $derived(
    /^-?\d+$/.test(seed.trim()) && Number.isSafeInteger(Number(seed))
      ? null
      : "Use a whole number.",
  );

  async function save(event: Event) {
    event.preventDefault();
    if (busy || nameProblem !== null || seedProblem !== null) return;
    busy = true;
    failure = null;
    try {
      await project.saveSettings({
        name: name.trim(),
        seed: Number(seed),
        team_colours: colours,
      });
      open = false;
    } catch (error) {
      failure = asApiError(error);
    } finally {
      busy = false;
    }
  }
</script>

<Dialog bind:open title="Project settings" {onclose}>
  <form id="{uid}-form" onsubmit={save}>
    <TextField
      label="Name"
      bind:value={name}
      error={nameProblem ?? undefined}
      autocomplete="off"
    />
    <TextField
      label="Seed"
      bind:value={seed}
      error={seedProblem ?? undefined}
      hint="Seeds the random numbers of the simulations."
      inputmode="numeric"
      autocomplete="off"
    />
    <TeamColours {colours} onchange={(next) => (colours = next)} />
    {#if failure}<ErrorNotice error={failure} />{/if}
  </form>
  {#snippet actions()}
    <Button onclick={() => (open = false)}>Cancel</Button>
    <Button
      variant="primary"
      type="submit"
      form="{uid}-form"
      disabled={busy || nameProblem !== null || seedProblem !== null}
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
