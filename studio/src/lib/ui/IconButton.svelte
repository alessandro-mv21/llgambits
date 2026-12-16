<script lang="ts">
  import type { HTMLButtonAttributes } from "svelte/elements";
  import { guardClick } from "./guard";
  import type { LucideIcon } from "@lucide/svelte";

  interface Props extends Omit<HTMLButtonAttributes, "children"> {
    icon: LucideIcon;
    /** The accessible name; also the tooltip. */
    label: string;
    /**
     * Why the button is disabled. With a reason the button stays focusable
     * (`aria-disabled`) and the reason is part of its tooltip and its
     * description; without one the button is natively disabled.
     */
    disabledReason?: string;
  }

  let {
    icon: Icon,
    label,
    disabled = false,
    disabledReason,
    type = "button",
    onclick,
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
  class="icon-button"
  class:is-disabled={disabled}
  aria-label={label}
  title={explained ? `${label}: ${disabledReason}` : label}
  onclick={guardClick(explained, onclick)}
>
  <Icon size={18} aria-hidden="true" />
  {#if explained}<span
      id="{uid}-reason"
      class="visually-hidden"
      aria-hidden="true"
    >
      {disabledReason}
    </span>{/if}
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
  .icon-button:not(.is-disabled):hover {
    background: var(--sunken);
    border-color: var(--rule);
  }
  .is-disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
</style>
