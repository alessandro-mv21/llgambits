<script lang="ts" module>
  import type { Facing, Team } from "../content/types";
  import type {
    ResolvedToken,
    TokenBadge,
    TokenHp,
    TokenResource,
  } from "../presentation/look";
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
    /** Hit points, drawn as a bar on the token; none without it. */
    hp?: TokenHp | null;
    /** The unit's resources, drawn under the hit points; none without them. */
    resources?: TokenResource[];
    /** The unit's statuses, drawn along the top of the token. */
    badges?: TokenBadge[];
    /** The unit is KO: its token is drawn grey. */
    ko?: boolean;
    /** The unit is charging a skill. */
    charging?: boolean;
    /** The unit is the one whose turn it is. */
    active?: boolean;
    /** Milliseconds the token flashes for, when it has just been hit. */
    flash?: number;
  }

  /** A number rising over a cell, such as the damage a unit has taken. */
  export interface BoardFloat {
    /** Tells it from the others; unique on the board. */
    id: number;
    cell: Cell;
    text: string;
    tone: "damage" | "heal" | "miss";
    /** Milliseconds it takes to rise and fade. */
    duration: number;
  }

  /** The handle that turns a unit, drawn at the corner of its cell. */
  export interface FacingHandle {
    cell: Cell;
    /** The way the unit is turned; none draws a dot instead of an arrow. */
    facing: Facing | null;
    /** What the handle does, as a tooltip. */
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
  import ZonePattern from "../presentation/ZonePattern.svelte";
  import {
    ARROW_FACING,
    cellAt,
    cellKey,
    cellsBetween,
    cellRect,
    elevationTint,
    groupByCell,
    inside,
    layoutFor,
    neighbour,
    TURN,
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
    /** Numbers rising over cells, drawn above the tokens. */
    floats?: BoardFloat[];
    /**
     * The cell the keyboard is on; none until the user first presses an arrow.
     * One that is not on the board (after a resize) counts as none.
     */
    cursor?: Cell | null;
    /**
     * Painting: a press on any cell, a token's included, starts a stroke
     * instead of being a click or a drag.
     */
    paint?: boolean;
    /**
     * A handle to turn a unit, drawn over the board. A press on it is neither
     * a click on a cell, nor a drag, nor a stroke: it only calls `onhandle`.
     * It is not drawn while painting, and it is hidden from screen readers (the
     * grid is one tab stop; whoever uses the handle offers a button as well).
     */
    handle?: FacingHandle | null;
    /** A click on the handle. */
    onhandle?: () => void;
    /**
     * A click on a cell (a press and a release on it, even with a token
     * dragged a little), or Enter or Space on the cursor cell, with the event
     * that caused it. Not called while painting.
     */
    oncell?: (cell: Cell, event: PointerEvent | KeyboardEvent) => void;
    /**
     * The pointer moves onto another cell, or off the board (`null`). Called
     * once for each cell it goes over, never for the same one twice in a row.
     */
    onhover?: (cell: Cell | null) => void;
    /** A token has been pressed and dragged: the drag starts. */
    ondragstart?: (key: string) => void;
    /** A dragged token is let go on another cell. */
    ondrop?: (key: string, cell: Cell) => void;
    /**
     * A drag that started ends without a drop: cancelled, with Escape, let go
     * outside the board, or let go on the cell it started on (which is also a
     * click).
     */
    ondragend?: () => void;
    /** While painting, a stroke starts on the pressed cell. */
    onstrokestart?: (cell: Cell, event: PointerEvent) => void;
    /**
     * A stroke reaches a cell it has not been on since it last left one. A
     * fast move reports every cell on the way, in order. Nothing is reported
     * while the pointer is outside the board.
     */
    onstroke?: (cell: Cell, event: PointerEvent) => void;
    /** The stroke is over: released anywhere, cancelled or interrupted. */
    onstrokeend?: () => void;
    /**
     * An arrow key asks for the cursor to move there; never past the edge,
     * and not with Shift, which is left to the page. The event tells a key
     * held (`repeat`) from a press.
     */
    oncursor?: (cell: Cell, event: KeyboardEvent) => void;
  }

  let {
    board,
    tokens,
    teamColours,
    zoneLooks,
    highlights = [],
    floats = [],
    cursor = null,
    paint = false,
    handle = null,
    onhandle,
    oncell,
    onhover,
    ondragstart,
    ondrop,
    ondragend,
    onstrokestart,
    onstroke,
    onstrokeend,
    oncursor,
  }: Props = $props();

  const uid = $props.id();

  /** Pixels the pointer has to travel before a press on a token is a drag. */
  const DRAG_DISTANCE = 4;
  /** How much of its cell a token fills. */
  const TOKEN_SHARE = 0.8;

  let room = $state({ w: 0, h: 0 });
  let svg: SVGSVGElement;
  /** The pointer that is down on the board, from its press to its release. */
  let press = $state<{
    pointerId: number;
    cell: Cell;
    start: Point;
    /** The token pressed, if it can be dragged. */
    key: string | null;
    dragging: boolean;
    /** Whether the press is a paint stroke, as the board was when it began. */
    stroke: boolean;
    /** The stroke's last cell. */
    last: Cell;
  } | null>(null);
  let pointer = $state<Point | null>(null);
  /** The cell last reported to `onhover`. */
  let hovered: Cell | null = null;

  /** The cursor if it is on the board. */
  const live = $derived(
    cursor && inside(cursor, board.width, board.height) ? cursor : null,
  );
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

  /** Ends the press and tells what it was in the middle of. */
  function cancelPress() {
    if (!press) return;
    const { dragging, stroke } = press;
    press = null;
    pointer = null;
    if (stroke) onstrokeend?.();
    else if (dragging) ondragend?.();
  }

  /** Reports the cells of the stroke from its last one to the one under the pointer. */
  function extendStroke(target: Cell | null, event: PointerEvent) {
    if (!press || !target) return;
    for (const cell of cellsBetween(press.last, target))
      onstroke?.(cell, event);
    press.last = target;
  }

  /** Reports the cell under the pointer when it is not the one reported last. */
  function hover(target: Cell | null) {
    const same =
      target === null || hovered === null
        ? target === hovered
        : cellKey(target) === cellKey(hovered);
    if (same) return;
    hovered = target;
    onhover?.(target);
  }

  function onpointerdown(event: PointerEvent) {
    if (event.button !== 0 || press) return;
    const start = pointOf(event);
    const cell = cellAt(start, layout);
    if (!cell) return;
    const token = paint ? undefined : tokensAt.get(cellKey(cell))?.at(-1);
    press = {
      pointerId: event.pointerId,
      cell,
      start,
      key: token?.key ?? null,
      dragging: false,
      stroke: paint,
      last: cell,
    };
    pointer = start;
    if (paint) onstrokestart?.(cell, event);
  }

  function onpointermove(event: PointerEvent) {
    if (!press || event.pointerId !== press.pointerId) return;
    if (event.buttons === 0) {
      cancelPress();
      return;
    }
    pointer = pointOf(event);
    if (press.stroke) {
      extendStroke(cellAt(pointer, layout), event);
      return;
    }
    const moved = Math.hypot(
      pointer.x - press.start.x,
      pointer.y - press.start.y,
    );
    if (press.key !== null && !press.dragging && moved >= DRAG_DISTANCE) {
      press.dragging = true;
      ondragstart?.(press.key);
    }
  }

  function onsvgpointermove(event: PointerEvent) {
    hover(cellAt(pointOf(event), layout));
  }

  function onpointerup(event: PointerEvent) {
    if (!press || event.pointerId !== press.pointerId) return;
    const { cell, key, dragging, stroke } = press;
    const target = cellAt(pointOf(event), layout);
    if (stroke) {
      extendStroke(target, event);
      cancelPress();
      return;
    }
    const home = target !== null && cellKey(target) === cellKey(cell);
    if (dragging && key !== null && target && !home) {
      press = null;
      pointer = null;
      ondrop?.(key, target);
      return;
    }
    cancelPress();
    if (home) oncell?.(target, event);
  }

  function onpointercancel(event: PointerEvent) {
    if (press && event.pointerId === press.pointerId) cancelPress();
  }

  /** Escape gives up the drag or the stroke in progress. */
  function onwindowkeydown(event: KeyboardEvent) {
    if (event.key === "Escape") cancelPress();
  }

  /**
   * Arrows move the cursor; Enter and Space act on it. Every other key, and
   * the arrows with Shift (for the page to use) or with Alt, Ctrl or Meta
   * (browser shortcuts), are left alone and bubble up to the page.
   */
  function onkeydown(event: KeyboardEvent) {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey)
      return;
    if (Object.hasOwn(ARROW_FACING, event.key)) {
      event.preventDefault();
      const next = live
        ? neighbour(live, ARROW_FACING[event.key], board.width, board.height)
        : ([0, 0] as Cell);
      if (next) oncursor?.(next, event);
    } else if ((event.key === "Enter" || event.key === " ") && live) {
      event.preventDefault();
      oncell?.(live, event);
    }
  }
</script>

<svelte:window
  {onpointermove}
  {onpointerup}
  {onpointercancel}
  onkeydown={onwindowkeydown}
/>

<div class="board" bind:clientWidth={room.w} bind:clientHeight={room.h}>
  <svg
    bind:this={svg}
    role="grid"
    aria-label="Board"
    aria-activedescendant={live ? cellId(live) : undefined}
    tabindex="0"
    width={layout.width}
    height={layout.height}
    {onpointerdown}
    onpointermove={onsvgpointermove}
    onpointerleave={() => hover(null)}
    {onkeydown}
  >
    <defs>
      {#each patterned as zone (zone)}
        {@const look = zoneLooks[zone]}
        <ZonePattern id={patternId(zone)} {look} />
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
          </g>
        {/each}
      </g>
    {/each}

    {#each highlights as highlight, i (i)}
      {#each highlight.cells as cell, j (j)}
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
          <!-- The tooltip names the unit; the grid cell already names it for a screen reader. -->
          <div
            class="hover"
            class:flash={token.flash}
            style:--flash="{token.flash ?? 0}ms"
            title={token.label}
          >
            <Token
              look={token.look}
              team={token.team}
              {teamColours}
              facing={token.facing}
              size={tokenSize}
              label={token.label}
              hp={token.hp}
              resources={token.resources}
              badges={token.badges}
              ko={token.ko}
              charging={token.charging}
              active={token.active}
            />
          </div>
        </foreignObject>
      {/each}
    </g>

    <g aria-hidden="true">
      {#each floats as float (float.id)}
        {@const rect = cellRect(float.cell, layout)}
        <text
          data-part="float"
          data-tone={float.tone}
          class="float"
          style:--rise="{layout.size * 0.5}px"
          style:--float="{float.duration}ms"
          x={rect.x + rect.width / 2}
          y={rect.y + rect.height * 0.4}
          text-anchor="middle"
          font-size={Math.max(12, layout.size * 0.36)}
        >
          {float.text}
        </text>
      {/each}
    </g>

    <g aria-hidden="true">
      {#each rows as y (y)}
        {#each columns as x (x)}
          {#if elevationAt(x, y) !== 0}
            {@const rect = cellRect([x, y], layout)}
            <text
              data-part="elevation"
              class="elevation"
              x={rect.x + rect.width - 3}
              y={rect.y + rect.height - 3}
              text-anchor="end"
              font-size={Math.max(10, layout.size * 0.3)}
            >
              {elevationAt(x, y)}
            </text>
          {/if}
        {/each}
      {/each}
    </g>

    {#if handle && !paint}
      {@const rect = cellRect(handle.cell, layout)}
      {@const radius = Math.max(6, layout.size * 0.16)}
      <!-- A press here must not reach the board, which would start a click or a drag. -->
      <g
        data-part="handle"
        class="handle"
        aria-hidden="true"
        transform="translate({rect.x + rect.width - radius - 1} {rect.y +
          radius +
          1})"
        onpointerdown={(event) => event.stopPropagation()}
        onclick={() => onhandle?.()}
      >
        <title>{handle.label}</title>
        <circle r={radius} />
        {#if handle.facing}
          <path
            d="M0 {-radius * 0.55} L{radius * 0.5} {radius * 0.15} H{radius *
              0.18} V{radius * 0.55} H{-radius * 0.18} V{radius *
              0.15} H{-radius * 0.5} Z"
            transform="rotate({TURN[handle.facing]})"
          />
        {:else}
          <circle r={radius * 0.25} class="dot" />
        {/if}
      </g>
    {/if}

    {#if live}
      {@const rect = cellRect(live, layout)}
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
  /* The rings and badges of a token reach past its box. */
  foreignObject {
    overflow: visible;
  }
  .hover {
    line-height: 0;
  }
  .hover.flash {
    animation: flash var(--flash) ease-out;
  }
  @keyframes flash {
    0%,
    40% {
      filter: brightness(2.2) saturate(0.4);
    }
    100% {
      filter: none;
    }
  }
  /* The halo in the board's colour keeps a number readable over any token. */
  .float {
    font-weight: 700;
    stroke: var(--board);
    stroke-width: 3;
    stroke-linejoin: round;
    paint-order: stroke;
    pointer-events: none;
    animation: rise var(--float) ease-out forwards;
  }
  .float[data-tone="damage"] {
    fill: var(--danger);
  }
  .float[data-tone="heal"] {
    fill: var(--positive);
  }
  .float[data-tone="miss"] {
    fill: var(--ink-muted);
  }
  @keyframes rise {
    from {
      opacity: 1;
      transform: translateY(0);
    }
    70% {
      opacity: 1;
    }
    to {
      opacity: 0;
      transform: translateY(calc(-1 * var(--rise)));
    }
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
  /* A halo in the board's colour keeps the number readable over a token. */
  .elevation {
    fill: var(--ink);
    stroke: var(--board);
    stroke-width: 3;
    stroke-linejoin: round;
    paint-order: stroke;
    pointer-events: none;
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
  .handle {
    cursor: pointer;
  }
  .handle circle {
    fill: var(--surface);
    stroke: var(--accent);
    stroke-width: 2;
  }
  .handle path,
  .handle .dot {
    fill: var(--ink);
    stroke: none;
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
