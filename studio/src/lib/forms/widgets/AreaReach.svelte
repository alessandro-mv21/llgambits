<script lang="ts">
  import type { AreaShape } from "../area";
  import Node from "../Node.svelte";
  import { set } from "../paths";
  import { humanize } from "../schema";
  import AreaPreview from "./AreaPreview.svelte";
  import type { GroupProps } from "./registry";

  /**
   * Edits how far a skill can be aimed and what it covers there: the numbers,
   * and a preview of the reach and of the area at one example target. The
   * preview is display only; the engine decides what is in reach.
   */
  let { shape, value, onchange, path }: GroupProps = $props();

  const NAMES = ["max_distance", "vertical_range", "area"] as const;

  const area = $derived(
    typeof value.area === "object" && value.area !== null
      ? (value.area as Record<string, unknown>)
      : {},
  );
  const number = (x: unknown) => (typeof x === "number" ? x : 0);
  const areaShape = $derived(
    typeof area.shape === "string" ? (area.shape as AreaShape) : "point",
  );
</script>

<div class="reach">
  <div class="fields">
    {#each NAMES as name (name)}
      <Node
        node={shape.properties[name]}
        value={value[name]}
        onchange={(next) => onchange(set(value, [name], next))}
        path={[...path, name]}
        label={humanize(name)}
      />
    {/each}
  </div>
  <AreaPreview
    maxDistance={number(value.max_distance)}
    shape={areaShape}
    radius={number(area.radius)}
  />
</div>

<style>
  .reach {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    gap: var(--space-4);
  }
  .fields {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
    flex: 1 1 16rem;
  }
</style>
