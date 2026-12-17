<script lang="ts" module>
  import type { Facing, Team } from "../content/types";
  import type { ResolvedToken } from "../presentation/look";
  import type { Cell } from "./geometry";

  /** A token on the board: a unit, drawn on its cell. */
  export interface BoardToken {
    /** Names the token in the callbacks; unique on the board. */
    key: string;
    cell: Cell;
    look: ResolvedToken;
    team: Team;
    /** The way it is turned; none draws no notch. */
    facing?: Facing | null;
    /** The accessible name of the unit, such as "Iron Knight, player". */
    label: string;
  }

  /** What a highlight says about its cells. */
  export type HighlightKind = "reach" | "area" | "selection" | "problem";

  /** Cells to mark over the board. */
  export interface Highlight {
    cells: Cell[];
    kind: HighlightKind;
  }
</script>

<script lang="ts">
  import type { BoardDef } from "../content/types";
  import Icon from "../presentation/Icon.svelte";
  import type { ResolvedZone } from "../presentation/look";
  import Token from "../presentation/Token.svelte";
  import {
    cellAt,
    cellKey,
    cellRect,
    elevationTint,
    groupByCell,
    layoutFor,
    neighbour,
    type Point,
  } from "./geometry";

  interface Props {
    /** The grid: its size, obstacles, elevation and zones. */
    board: BoardDef;
    /** The units on it, drawn above the cells. */
    tokens: BoardToken[];
    /** The colour of each team's ring. */
    teamColours: Record<Team, string>;
    /** How each zone looks, by zone id. A zone with no entry is drawn plain and grey. */
    zoneLooks: Record<string, ResolvedZone>;
    /** Marks over the cells, in drawing order. */
    highlights?: Highlight[];
    /** The cell the keyboard is on; none until the user first presses an arrow. */
    cursor?: Cell | null;
    /** A click on a cell, or Enter or Space on the cursor cell, with the event that caused it. */
    oncell?: (cell: Cell, event: PointerEvent | KeyboardEvent) => void;
    /** A token has been pressed and dragged: the drag starts. */
    ondragstart?: (key: string) => void;
    /** A dragged token is let go on a cell. Not called when it is let go outside the board. */
    ondrop?: (key: string, cell: Cell) => void;
    /** An arrow key asks for the cursor to move there; never past the edge. */
    oncursor?: (cell: Cell) => void;
  }

  let {
    board,
    tokens,
    teamColours,
    zoneLooks,
    highlights = [],
    cursor = null,
    oncell,
    ondragstart,
    ondrop,
    oncursor,
  }: Props = $props();

  const uid = $props.id();

  /** Pixels the pointer has to travel before a press on a token is a drag. */
  const DRAG_DISTANCE = 4;
  /** How much of its cell a token fills. */
  const TOKEN_SHARE = 0.8;

  const DIRECTIONS: Record<string, Facing> = {
    ArrowUp: "up",
    ArrowDown: "down",
    ArrowLeft: "left",
    ArrowRight: "right",
  };

  let room = $state({ w: 0, h: 0 });
  let svg: SVGSVGElement;
  let press = $state<{
    cell: Cell;
    start: Point;
    key: string | null;
    dragging: boolean;
  } | null>(null);
  let pointer = $state<Point | null>(null);

  const layout = $derived(layoutFor(board.width, board.height, room));
  const columns = $derived(Array.from({ length: board.width }, (_, x) => x));
  const rows = $derived(Array.from({ length: board.height }, (_, y) => y));

  const obstacles = $derived(new Set((board.obstacles ?? []).map(cellKey)));
  const maxElevation = $derived(Math.max(0, ...(board.elevation ?? []).flat()));
  const elevationAt = (x: number, y: number) => board.elevation?.[y]?.[x] ?? 0;

  /** The ids of the zones of each cell, in the board's order. */
  const zonesAt = $derived(groupByCell(board.zones ?? [], (zone) => zone.cell));
  /** Each zone id on the board, numbered for the ids of its pattern. */
  const zoneIds = $derived([
    ...new Set((board.zones ?? []).map((zone) => zone.zone)),
  ]);
  const patternId = (zone: string) => `${uid}-zone-${zoneIds.indexOf(zone)}`;
  const patterned = $derived(
    zoneIds.filter((zone) => (zoneLooks[zone]?.pattern ?? "plain") !== "plain"),
  );

  const tokensAt = $derived(groupByCell(tokens, (token) => token.cell));
  const tokenSize = $derived(layout.size * TOKEN_SHARE);

  const cellId = (cell: Cell) => `${uid}-cell-${cell[0]}-${cell[1]}`;

  /** What a screen reader says of a cell: where it is, then what is there. */
  function nameOf(x: number, y: number): string {
    const key = cellKey([x, y]);
    const elevation = elevationAt(x, y);
    return [
      `${x}, ${y}`,
      elevation !== 0 ? `elevation ${elevation}` : null,
      obstacles.has(key) ? "obstacle" : null,
      ...(zonesAt.get(key) ?? []).map((zone) => `zone ${zone.zone}`),
      ...(tokensAt.get(key) ?? []).map((token) => `unit ${token.label}`),
    ]
      .filter((part) => part !== null)
      .join(", ");
  }

  const dragged = $derived(
    press?.dragging ? tokens.find((token) => token.key === press?.key) : null,
  );
  const dropTarget = $derived(
    dragged && pointer ? cellAt(pointer, layout) : null,
  );

  function pointOf(event: PointerEvent): Point {
    const box = svg.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  }

  function onpointerdown(event: PointerEvent) {
    if (event.button !== 0) return;
    const start = pointOf(event);
    const cell = cellAt(start, layout);
    if (!cell) return;
    const token = tokensAt.get(cellKey(cell))?.at(-1);
    press = { cell, start, key: token?.key ?? null, dragging: false };
    pointer = start;
  }

  function onpointermove(event: PointerEvent) {
    if (!press) return;
    pointer = pointOf(event);
    const moved = Math.hypot(
      pointer.x - press.start.x,
      pointer.y - press.start.y,
    );
    if (press.key !== null && !press.dragging && moved >= DRAG_DISTANCE) {
      press.dragging = true;
      ondragstart?.(press.key);
    }
  }

  function onpointerup(event: PointerEvent) {
    if (!press) return;
    const { cell, key, dragging } = press;
    const target = cellAt(pointOf(event), layout);
    press = null;
    pointer = null;
    if (!target) return;
    if (dragging && key !== null) ondrop?.(key, target);
    else if (!dragging && cellKey(target) === cellKey(cell))
      oncell?.(target, event);
  }

  function onpointercancel() {
    press = null;
    pointer = null;
  }

  /**
   * Arrows move the cursor, with Shift too; Enter and Space act on it. Every
   * other key, and the arrows with Alt, Ctrl or Meta (browser shortcuts), are
   * left alone and bubble up to the page.
   */
  function onkeydown(event: KeyboardEvent) {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (Object.hasOwn(DIRECTIONS, event.key)) {
      event.preventDefault();
      const next = cursor
        ? neighbour(cursor, DIRECTIONS[event.key], board.width, board.height)
        : ([0, 0] as Cell);
      if (next) oncursor?.(next);
    } else if ((event.key === "Enter" || event.key === " ") && cursor) {
      event.preventDefault();
      oncell?.(cursor, event);
    }
  }
</script>

<svelte:window {onpointermove} {onpointerup} {onpointercancel} />

<div class="board" bind:clientWidth={room.w} bind:clientHeight={room.h}>
  <svg
    bind:this={svg}
    role="grid"
    aria-label="Board"
    aria-activedescendant={cursor ? cellId(cursor) : undefined}
    tabindex="0"
    width={layout.width}
    height={layout.height}
    {onpointerdown}
    {onkeydown}
  >
    <defs>
      {#each patterned as zone (zone)}
        {@const look = zoneLooks[zone]}
        <pattern
          id={patternId(zone)}
          width="8"
          height="8"
          patternUnits="userSpaceOnUse"
        >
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
      {/each}
    </defs>

    {#each rows as y (y)}
      <g role="row">
        {#each columns as x (x)}
          {@const rect = cellRect([x, y], layout)}
          {@const zones = zonesAt.get(cellKey([x, y])) ?? []}
          {@const elevation = elevationAt(x, y)}
          <g role="gridcell" id={cellId([x, y])} aria-label={nameOf(x, y)}>
            <rect
              data-part="tint"
              class="cell"
              x={rect.x}
              y={rect.y}
              width={rect.width}
              height={rect.height}
              fill="var(--ink)"
              fill-opacity={elevationTint(elevation, maxElevation) * 0.3}
            />
            {#if obstacles.has(cellKey([x, y]))}
              <rect
                data-part="obstacle"
                x={rect.x}
                y={rect.y}
                width={rect.width}
                height={rect.height}
                fill="var(--ink-muted)"
              />
            {/if}
            {#each zones as zone, i (i)}
              {@const look = zoneLooks[zone.zone]}
              {@const colour = look?.colour ?? "var(--ink-muted)"}
              {@const width = rect.width / zones.length}
              {@const left = rect.x + i * width}
              <g data-part="zone" data-zone={zone.zone}>
                <rect
                  data-part="zone-fill"
                  x={left}
                  y={rect.y}
                  {width}
                  height={rect.height}
                  fill={colour}
                  fill-opacity="0.3"
                />
                {#if look && look.pattern !== "plain"}
                  <rect
                    data-part="zone-pattern"
                    x={left}
                    y={rect.y}
                    {width}
                    height={rect.height}
                    fill="url(#{patternId(zone.zone)})"
                  />
                {/if}
                <rect
                  x={left + 1}
                  y={rect.y + 1}
                  width={width - 2}
                  height={rect.height - 2}
                  fill="none"
                  stroke={colour}
                  stroke-width="2"
                />
                {#if look?.icon}
                  <g
                    transform="translate({left + 3} {rect.y + 3})"
                    style:color={colour}
                  >
                    <Icon
                      name={look.icon}
                      size={Math.min(layout.size * 0.36, width - 6)}
                    />
                  </g>
                {/if}
              </g>
            {/each}
            {#if elevation !== 0}
              <text
                data-part="elevation"
                x={rect.x + rect.width - 3}
                y={rect.y + rect.height - 3}
                text-anchor="end"
                font-size={Math.max(10, layout.size * 0.3)}
                fill={obstacles.has(cellKey([x, y]))
                  ? "var(--board)"
                  : "var(--ink)"}
              >
                {elevation}
              </text>
            {/if}
          </g>
        {/each}
      </g>
    {/each}

    {#each highlights as highlight, i (i)}
      {#each highlight.cells as cell (cellKey(cell))}
        {@const rect = cellRect(cell, layout)}
        <rect
          data-part="highlight"
          data-kind={highlight.kind}
          class="highlight"
          x={rect.x + 1.5}
          y={rect.y + 1.5}
          width={rect.width - 3}
          height={rect.height - 3}
        />
      {/each}
    {/each}

    <g aria-hidden="true">
      {#each tokens as token (token.key)}
        {@const rect = cellRect(token.cell, layout)}
        <foreignObject
          x={rect.x + (layout.size - tokenSize) / 2}
          y={rect.y + (layout.size - tokenSize) / 2}
          width={tokenSize}
          height={tokenSize}
          opacity={token === dragged ? 0.35 : 1}
        >
          <Token
            look={token.look}
            team={token.team}
            {teamColours}
            facing={token.facing}
            size={tokenSize}
            label={token.label}
          />
        </foreignObject>
      {/each}
    </g>

    {#if cursor}
      {@const rect = cellRect(cursor, layout)}
      <rect
        data-part="cursor"
        class="cursor"
        x={rect.x + 1.5}
        y={rect.y + 1.5}
        width={rect.width - 3}
        height={rect.height - 3}
      />
    {/if}

    {#if dragged && pointer}
      {#if dropTarget}
        {@const rect = cellRect(dropTarget, layout)}
        <rect
          data-part="drop-target"
          class="drop-target"
          x={rect.x + 1.5}
          y={rect.y + 1.5}
          width={rect.width - 3}
          height={rect.height - 3}
        />
      {/if}
      <g aria-hidden="true">
        <foreignObject
          data-part="drag"
          x={pointer.x - tokenSize / 2}
          y={pointer.y - tokenSize / 2}
          width={tokenSize}
          height={tokenSize}
          opacity="0.85"
          pointer-events="none"
        >
          <Token
            look={dragged.look}
            team={dragged.team}
            {teamColours}
            facing={dragged.facing}
            size={tokenSize}
            label={dragged.label}
          />
        </foreignObject>
      </g>
    {/if}
  </svg>
</div>

<style>
  .board {
    width: 100%;
    height: 100%;
    overflow: auto;
    background: var(--board);
  }
  svg {
    display: block;
    user-select: none;
    touch-action: none;
  }
  svg:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .cell {
    stroke: var(--border);
    stroke-width: 1;
    shape-rendering: crispEdges;
  }
  .highlight {
    pointer-events: none;
  }
  .highlight[data-kind="reach"] {
    fill: var(--accent);
    fill-opacity: 0.25;
  }
  .highlight[data-kind="area"] {
    fill: var(--info);
    fill-opacity: 0.3;
    stroke: var(--info);
    stroke-width: 2;
    stroke-dasharray: 5 3;
  }
  .highlight[data-kind="selection"] {
    fill: none;
    stroke: var(--accent);
    stroke-width: 3;
  }
  .highlight[data-kind="problem"] {
    fill: var(--danger);
    fill-opacity: 0.2;
    stroke: var(--danger);
    stroke-width: 2;
  }
  .cursor {
    fill: none;
    stroke: var(--ink);
    stroke-width: 2;
    stroke-dasharray: 4 3;
    pointer-events: none;
  }
  .drop-target {
    fill: none;
    stroke: var(--accent);
    stroke-width: 2;
    pointer-events: none;
  }
</style>
