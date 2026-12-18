<script lang="ts">
  import Icon from "./Icon.svelte";
  import { inkOn, type ResolvedBadge } from "./look";

  interface Props {
    /** What to draw: the colour and the icon, or the label when there is no icon. */
    look: ResolvedBadge;
    /** More text after the icon or the label, such as the turns a status has left. */
    text?: string;
    /** Size of the text in pixels, the icon in proportion; the small text of the interface when omitted. */
    size?: number;
  }

  let { look, text, size }: Props = $props();
</script>

<span
  class="badge"
  style:background-color={look.colour}
  style:color={inkOn(look.colour)}
  style:font-size={size === undefined ? undefined : `${size}px`}
>
  {#if look.icon}
    <Icon
      name={look.icon}
      size={size === undefined ? 14 : Math.round(size * 1.2)}
      label={look.label}
    />
  {:else}
    <span>{look.label}</span>
  {/if}
  {#if text}<span>{text}</span>{/if}
</span>

<style>
  .badge {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
    padding: 0 var(--space-1);
    font-family: var(--font-sans);
    font-size: var(--text-xs);
    font-weight: 600;
    line-height: 1.4;
    white-space: nowrap;
    border-radius: var(--radius-sm);
  }
</style>
