<script lang="ts">
  import type { Snippet } from "svelte";
  import type { HTMLButtonAttributes } from "svelte/elements";
  import { guardClick } from "./guard";

  interface Props extends Omit<HTMLButtonAttributes, "children"> {
    variant?: "primary" | "secondary" | "quiet";
    /**
     * Why the button is disabled. With a reason the button stays focusable
     * (`aria-disabled`) and the reason is its tooltip and its description;
     * without one the button is natively disabled.
     */
    disabledReason?: string;
    children: Snippet;
  }

  let {
    variant = "secondary",
    disabled = false,
    disabledReason,
    type = "button",
    title,
    onclick,
    children,
    ...rest
  }: Props = $props();

  const uid = $props.id();
  const explained = $derived(!!disabled && !!disabledReason);
</script>

<button
  {...rest}
  {type}
  disabled={disabled && !explained}
  aria-disabled={explained ? "true" : undefined}
  aria-describedby={explained ? `${uid}-reason` : undefined}
  class="button {variant}"
  class:is-disabled={disabled}
  title={explained ? disabledReason : title}
  onclick={guardClick(explained, onclick)}
>
  {@render children()}
  {#if explained}<span
      id="{uid}-reason"
      class="visually-hidden"
      aria-hidden="true"
    >
      {disabledReason}
    </span>{/if}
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
  .button:not(.is-disabled):hover {
    border-color: var(--ink-muted);
  }
  .primary {
    color: var(--accent-ink);
    background: var(--accent);
    border-color: var(--accent);
    font-weight: 600;
  }
  .primary:not(.is-disabled):hover {
    border-color: var(--ink);
  }
  .quiet {
    background: transparent;
    border-color: transparent;
  }
  .quiet:not(.is-disabled):hover {
    background: var(--sunken);
    border-color: var(--rule);
  }
  .is-disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
</style>
