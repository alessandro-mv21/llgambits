<script lang="ts">
  import {
    areaCells,
    GRID_SIZE,
    reachCells,
    USER,
    type AreaShape,
    type Cell,
  } from "../area";

  interface Props {
    /** Farthest cell the skill can be aimed at, in steps. */
    maxDistance: number;
    shape: AreaShape;
    radius: number;
  }

  let { maxDistance, shape, radius }: Props = $props();

  const CELL = 22;
  const SIZE = GRID_SIZE * CELL;

  // The example is aimed a few steps to the right of the user, as far as the
  // reach goes, so that the area does not hide behind the user.
  const target = $derived<Cell>([
    USER[0] + Math.min(Math.max(maxDistance, 0), 3),
    USER[1],
  ]);
  const reach = $derived(reachCells(maxDistance));
  const area = $derived(areaCells(shape, radius, target));
  const key = (cell: Cell) => cell[1] * GRID_SIZE + cell[0];
  const inReach = $derived(new Set(reach.map(key)));
  const inArea = $derived(new Set(area.map(key)));
  const cells = Array.from({ length: GRID_SIZE * GRID_SIZE }, (_, i): Cell => [
    i % GRID_SIZE,
    Math.floor(i / GRID_SIZE),
  ]);

  const plural = (n: number) => `${n} cell${n === 1 ? "" : "s"}`;
  const alternative = $derived(
    `Preview on a ${GRID_SIZE} by ${GRID_SIZE} grid. ` +
      `The user stands at the centre and can aim at ${plural(reach.length)}. ` +
      `Aimed at the ringed cell, the area covers ${plural(area.length)}.`,
  );
</script>

<figure class="preview">
  <svg
    viewBox="0 0 {SIZE} {SIZE}"
    width={SIZE}
    height={SIZE}
    role="img"
    aria-label={alternative}
  >
    {#each cells as cell (key(cell))}
      <rect
        class="cell"
        class:reach={inReach.has(key(cell))}
        class:area={inArea.has(key(cell))}
        class:user={cell[0] === USER[0] && cell[1] === USER[1]}
        class:target={cell[0] === target[0] && cell[1] === target[1]}
        x={cell[0] * CELL}
        y={cell[1] * CELL}
        width={CELL}
        height={CELL}
      />
    {/each}
    <circle
      class="user-mark"
      cx={USER[0] * CELL + CELL / 2}
      cy={USER[1] * CELL + CELL / 2}
      r={CELL / 4}
    />
    <circle
      class="target-mark"
      cx={target[0] * CELL + CELL / 2}
      cy={target[1] * CELL + CELL / 2}
      r={CELL / 2 - 3}
    />
  </svg>
  <figcaption>
    <span class="key">
      <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
        <rect class="swatch reach" x="1" y="1" width="12" height="12" />
      </svg>
      Reach
    </span>
    <span class="key">
      <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
        <rect class="swatch area" x="1" y="1" width="12" height="12" />
      </svg>
      Area
    </span>
    <span class="key">
      <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
        <circle class="user-mark" cx="7" cy="7" r="3.5" />
      </svg>
      User
    </span>
    <span class="key">
      <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
        <circle class="target-mark" cx="7" cy="7" r="5" />
      </svg>
      Aimed at
    </span>
  </figcaption>
</figure>

<style>
  .preview {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    margin: 0;
  }
  svg {
    flex: none;
  }
  .cell,
  .swatch {
    fill: var(--surface);
    stroke: var(--rule);
    stroke-width: 1;
  }
  .cell.reach,
  .swatch.reach {
    fill: var(--sunken);
    stroke: var(--border);
  }
  .cell.area,
  .swatch.area {
    fill: var(--accent);
    stroke: var(--surface);
  }
  .user-mark {
    fill: var(--ink);
    stroke: var(--surface);
    stroke-width: 1.5;
  }
  .target-mark {
    fill: none;
    stroke: var(--ink);
    stroke-width: 2;
  }
  figcaption {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1) var(--space-3);
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  .key {
    display: inline-flex;
    align-items: center;
    gap: var(--space-1);
  }
</style>
