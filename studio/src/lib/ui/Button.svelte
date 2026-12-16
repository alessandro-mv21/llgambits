<script lang="ts">
  import type { Snippet } from "svelte";
  import type { HTMLButtonAttributes } from "svelte/elements";

  interface Props extends Omit<HTMLButtonAttributes, "children"> {
    variant?: "primary" | "secondary" | "quiet";
    /** Why the button is disabled; shown as its tooltip while disabled. */
    disabledReason?: string;
    children: Snippet;
  }

  let {
    variant = "secondary",
    disabled = false,
    disabledReason,
    type = "button",
    title,
    children,
    ...rest
  }: Props = $props();
</script>

<button
  {...rest}
  {type}
  {disabled}
  class="button {variant}"
  title={disabled ? (disabledReason ?? title) : title}
>
  {@render children()}
</button>

<style>
  .button {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    padding: var(--space-1) var(--space-3);
    min-height: 32px;
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
    cursor: pointer;
  }
  .button:hover:not(:disabled) {
    border-color: var(--ink-muted);
  }
  .primary {
    color: var(--accent-ink);
    background: var(--accent);
    border-color: var(--accent);
    font-weight: 600;
  }
  .primary:hover:not(:disabled) {
    border-color: var(--ink);
  }
  .quiet {
    background: transparent;
    border-color: transparent;
  }
  .quiet:hover:not(:disabled) {
    background: var(--sunken);
    border-color: var(--rule);
  }
  .button:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
</style>
