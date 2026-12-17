<script lang="ts">
  import type { ResolvedZone } from "./look";

  interface Props {
    /** The id the fill of the zone refers to: `fill="url(#id)"`. */
    id: string;
    /** The zone's look; only a pattern other than `plain` is drawn. */
    look: Pick<ResolvedZone, "colour" | "pattern">;
  }

  let { id, look }: Props = $props();
</script>

<!-- Goes inside the `defs` of an SVG. -->
<pattern {id} width="8" height="8" patternUnits="userSpaceOnUse">
  {#if look.pattern === "hatch"}
    <path
      d="M-2 2 L2 -2 M0 8 L8 0 M6 10 L10 6"
      stroke={look.colour}
      stroke-width="1.5"
    />
  {:else if look.pattern === "dots"}
    <circle cx="4" cy="4" r="1.5" fill={look.colour} />
  {:else}
    <path d="M0 0 H8 M0 0 V8" stroke={look.colour} stroke-width="1" />
  {/if}
</pattern>
