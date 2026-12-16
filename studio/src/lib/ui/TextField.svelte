<script lang="ts">
  import type { HTMLInputAttributes } from "svelte/elements";

  interface Props extends Omit<HTMLInputAttributes, "value"> {
    label: string;
    value?: string;
    /** Help shown under the field. */
    hint?: string;
    /** Error shown under the field; marks the field invalid. */
    error?: string;
  }

  let {
    label,
    value = $bindable(""),
    hint,
    error,
    id,
    ...rest
  }: Props = $props();

  const uid = $props.id();
  const inputId = $derived(id ?? `field-${uid}`);
  const noteId = $derived(`${inputId}-note`);
</script>

<div class="field">
  <label for={inputId}>{label}</label>
  <input
    {...rest}
    id={inputId}
    bind:value
    aria-invalid={error ? true : undefined}
    aria-describedby={error || hint ? noteId : undefined}
  />
  {#if error}
    <p id={noteId} class="note error">{error}</p>
  {:else if hint}
    <p id={noteId} class="note">{hint}</p>
  {/if}
</div>

<style>
  .field {
    display: flex;
    flex-direction: column;
    gap: var(--space-1);
  }
  label {
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  input {
    min-height: 32px;
    padding: var(--space-1) var(--space-2);
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
  input[aria-invalid="true"] {
    border-color: var(--danger);
  }
  .note {
    margin: 0;
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  .note.error {
    color: var(--danger);
  }
</style>
