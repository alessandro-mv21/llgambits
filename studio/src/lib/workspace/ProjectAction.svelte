<script lang="ts">
  import { asApiError, type ApiError } from "../api/client";
  import Button from "../ui/Button.svelte";
  import TextField from "../ui/TextField.svelte";
  import ErrorNotice from "./ErrorNotice.svelte";

  interface Props {
    title: string;
    description: string;
    /** Label of the field. */
    label: string;
    placeholder?: string;
    /** Text of the submit button. */
    submit: string;
    /** Does the action with the trimmed field value; rejects with an ApiError. */
    run: (value: string) => Promise<void>;
  }

  let { title, description, label, placeholder, submit, run }: Props = $props();

  let value = $state("");
  let pending = $state(false);
  let error: ApiError | null = $state(null);

  async function onsubmit(event: SubmitEvent) {
    event.preventDefault();
    pending = true;
    error = null;
    try {
      await run(value.trim());
    } catch (caught) {
      error = asApiError(caught);
    } finally {
      pending = false;
    }
  }
</script>

<form class="action" {onsubmit}>
  <h2>{title}</h2>
  <p class="description">{description}</p>
  <TextField
    {label}
    {placeholder}
    bind:value
    error={error?.field ? error.message : undefined}
    autocomplete="off"
    spellcheck={false}
  />
  {#if error && !error.field}
    <ErrorNotice {error} />
  {/if}
  <div>
    <Button
      type="submit"
      variant="primary"
      disabled={pending || value.trim() === ""}
      disabledReason={pending
        ? undefined
        : `Fill in the ${label.toLowerCase()} first.`}
    >
      {pending ? "Working..." : submit}
    </Button>
  </div>
</form>

<style>
  .action {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
    padding: var(--space-4);
    background: var(--surface);
    border: var(--rule-width) solid var(--rule);
    border-radius: var(--radius-md);
  }
  h2 {
    margin: 0;
    font-size: var(--text-md);
  }
  .description {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
