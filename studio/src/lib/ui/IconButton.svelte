<script lang="ts">
  import type { HTMLButtonAttributes } from "svelte/elements";
  import type { LucideIcon } from "@lucide/svelte";

  interface Props extends Omit<HTMLButtonAttributes, "children"> {
    icon: LucideIcon;
    /** The accessible name; also the tooltip. */
    label: string;
    /** Why the button is disabled; shown as its tooltip while disabled. */
    disabledReason?: string;
  }

  let {
    icon: Icon,
    label,
    disabled = false,
    disabledReason,
    type = "button",
    ...rest
  }: Props = $props();
</script>

<button
  {...rest}
  {type}
  {disabled}
  class="icon-button"
  aria-label={label}
  title={disabled && disabledReason ? `${label}: ${disabledReason}` : label}
>
  <Icon size={18} aria-hidden="true" />
</button>

<style>
  .icon-button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    padding: 0;
    color: var(--ink);
    background: transparent;
    border: var(--rule-width) solid transparent;
    border-radius: var(--radius-md);
    cursor: pointer;
  }
  .icon-button:hover:not(:disabled) {
    background: var(--sunken);
    border-color: var(--rule);
  }
  .icon-button:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
</style>
