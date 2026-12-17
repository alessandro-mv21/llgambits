<script lang="ts">
  import Icon from "./Icon.svelte";
  import type { ResolvedZone } from "./look";
  import ZonePattern from "./ZonePattern.svelte";

  interface Props {
    /** What to draw: a cell as the board draws it with the zone on it. */
    look: ResolvedZone;
    /** Width and height in pixels. */
    size: number;
    /** The accessible name, such as "Lava zone". */
    label: string;
  }

  let { look, size, label }: Props = $props();

  const id = $props.id();
</script>

<svg
  viewBox="0 0 40 40"
  width={size}
  height={size}
  role="img"
  aria-label={label}
>
  <defs><ZonePattern id="{id}-pattern" {look} /></defs>
  <rect width="40" height="40" fill="var(--board)" />
  <rect width="40" height="40" fill={look.colour} fill-opacity="0.3" />
  {#if look.pattern !== "plain"}
    <rect width="40" height="40" fill="url(#{id}-pattern)" />
  {/if}
  <rect
    x="1"
    y="1"
    width="38"
    height="38"
    fill="none"
    stroke={look.colour}
    stroke-width="2"
  />
  {#if look.icon}
    <g transform="translate(4 4)" style:color={look.colour}>
      <Icon name={look.icon} size={16} />
    </g>
  {/if}
</svg>
