<script lang="ts">
  import { TURN } from "../board/geometry";
  import type { Facing, Team } from "../content/types";
  import Badge from "./Badge.svelte";
  import Icon from "./Icon.svelte";
  import { presentation } from "./presentation.svelte";
  import {
    inkOn,
    type ResolvedToken,
    type TokenBadge,
    type TokenHp,
    type TokenResource,
  } from "./look";

  interface Props {
    /** What to draw: shape, fill, and the sprite, the icon or the initials. */
    look: ResolvedToken;
    /** The side the unit fights for: a solid ring for the player, a dashed one for the opponent. */
    team: Team;
    /** The colour of each team's ring. */
    teamColours: Record<Team, string>;
    /** The way the unit is turned; a notch on the ring points there. Without one, no notch. */
    facing?: Facing | null;
    /** Width and height in pixels. */
    size: number;
    /** The accessible name, such as "Iron Knight, player". */
    label: string;
    /** The hit points to draw as a bar over the foot of the token. Without them, no bar. */
    hp?: TokenHp | null;
    /**
     * The unit's resources, drawn under the hit points one row each: pips for a
     * resource that holds six at most, a thin bar for a bigger one. One that
     * holds nothing is not drawn.
     */
    resources?: TokenResource[];
    /** The statuses of the unit, drawn along the top; the first few, then how many more there are. */
    badges?: TokenBadge[];
    /** The unit is out of the fight: the token is drawn grey and faded. */
    ko?: boolean;
    /** The unit is charging a skill: a dotted ring around the token. */
    charging?: boolean;
    /** The unit whose turn it is: a bold ring in the accent colour around the token. */
    active?: boolean;
  }

  let {
    look,
    team,
    teamColours,
    facing = null,
    size,
    label,
    hp = null,
    resources = [],
    badges = [],
    ko = false,
    charging = false,
    active = false,
  }: Props = $props();

  const id = $props.id();

  /** The corners of a regular polygon around (50, 50), the first at `start` degrees. */
  function corners(n: number, r: number, start: number): [number, number][] {
    return Array.from({ length: n }, (_, i) => {
      const angle = ((start + (360 / n) * i) * Math.PI) / 180;
      return [50 + r * Math.cos(angle), 50 + r * Math.sin(angle)];
    });
  }

  /** The corners of a shape inside a circle of radius `r`; none for the circle. */
  function polygon(
    shape: ResolvedToken["shape"],
    r: number,
  ): [number, number][] {
    switch (shape) {
      case "circle":
        return [];
      case "square":
        return corners(4, r, -135);
      case "diamond":
        return corners(4, r, -90);
      case "hexagon":
        return corners(6, r, -90);
      case "triangle":
        return corners(3, r, -90);
    }
  }

  /** The outline of a shape inside a circle of radius `r`, as an SVG path. */
  function outline(shape: ResolvedToken["shape"], r: number): string {
    const points = polygon(shape, r);
    if (points.length === 0) {
      return `M${50 - r} 50 A${r} ${r} 0 1 0 ${50 + r} 50 A${r} ${r} 0 1 0 ${50 - r} 50 Z`;
    }
    const path = points.map(([x, y]) => `${x.toFixed(2)} ${y.toFixed(2)}`);
    return `M${path.join(" L")} Z`;
  }

  /** The smallest box around the outline of a shape. */
  function bounds(shape: ResolvedToken["shape"], r: number) {
    const points = polygon(shape, r);
    if (points.length === 0)
      return { x: 50 - r, y: 50 - r, w: 2 * r, h: 2 * r };
    const xs = points.map(([x]) => x);
    const ys = points.map(([, y]) => y);
    const [x, y] = [Math.min(...xs), Math.min(...ys)];
    return { x, y, w: Math.max(...xs) - x, h: Math.max(...ys) - y };
  }

  /** How far the outline reaches from the centre towards a side. */
  function reach(
    shape: ResolvedToken["shape"],
    r: number,
    turn: number,
  ): number {
    const points = polygon(shape, r);
    if (points.length === 0) return r;
    const angle = ((turn - 90) * Math.PI) / 180;
    return Math.max(
      ...points.map(
        ([x, y]) => (x - 50) * Math.cos(angle) + (y - 50) * Math.sin(angle),
      ),
    );
  }

  const BODY = 33;
  const RING = 41;
  /** Radius of the ring of the acting unit, and of the one that charges: outside the team's. */
  const ACTIVE = 48;
  const CHARGE = 53;
  /** The bar of the hit points: where its track lies in the 100 by 100 box. */
  const HP_X = 20;
  const HP_Y = 84;
  const HP_WIDTH = 60;
  const HP_HEIGHT = 9;
  /** Resource rows: where the first lies under the bar of the hit points, and the step between rows. */
  const ROW_Y = 96;
  const ROW_STEP = 8;
  /** Up to this many a resource is drawn as pips. */
  const MAX_PIPS = 6;
  const PIP_RADIUS = 3.5;
  const PIP_STEP = 9;
  const RESOURCE_COLOUR = "#6aa8e8";
  /** How many badges a token shows before it only counts the rest. */
  const MAX_BADGES = 3;

  const body = $derived(outline(look.shape, BODY));
  const box = $derived(bounds(look.shape, BODY));
  const ring = $derived(outline(look.shape, RING));
  /** Where the notch sits: on the ring, in the facing's direction. */
  const notch = $derived(
    facing
      ? `translate(50 50) rotate(${TURN[facing]}) translate(0 ${-reach(look.shape, RING, TURN[facing]) + 2})`
      : null,
  );
  const ink = $derived(inkOn(look.colour));
  const colour = $derived(teamColours[team]);

  const share = $derived(
    hp && hp.max > 0 ? Math.min(1, Math.max(0, hp.value / hp.max)) : 0,
  );
  /** Green while it is healthy, amber below half, red below a quarter. */
  const hpColour = $derived(
    share > 0.5 ? "#5cc27a" : share > 0.25 ? "#e5b13a" : "#e0584a",
  );
  const rows = $derived(resources.filter((resource) => resource.max > 0));
  const shownBadges = $derived(badges.slice(0, MAX_BADGES));
  const hidden = $derived(badges.length - shownBadges.length);
</script>

<span
  class="token"
  role="img"
  aria-label={label}
  style:width="{size}px"
  style:height="{size}px"
  style:filter={ko ? "grayscale(1)" : undefined}
  style:opacity={ko ? 0.55 : undefined}
>
  <svg viewBox="0 0 100 100" width={size} height={size} aria-hidden="true">
    <path data-part="body" d={body} fill={look.colour} />
    {#if look.sprite}
      <clipPath id="{id}-clip"><path d={body} /></clipPath>
      <image
        data-part="sprite"
        href={presentation.assetUrl(look.sprite)}
        x={box.x}
        y={box.y}
        width={box.w}
        height={box.h}
        preserveAspectRatio="xMidYMid slice"
        clip-path="url(#{id}-clip)"
      />
    {/if}
    <path
      data-part="ring"
      d={ring}
      fill="none"
      stroke={colour}
      stroke-width="6"
      stroke-dasharray={team === "opponent" ? "12 7" : undefined}
      stroke-linejoin="round"
    />
    {#if active}
      <path
        data-part="active"
        d={outline(look.shape, ACTIVE)}
        fill="none"
        stroke="var(--accent)"
        stroke-width="5"
        stroke-linejoin="round"
      />
    {/if}
    {#if charging}
      <path
        data-part="charge"
        d={outline(look.shape, CHARGE)}
        fill="none"
        stroke="var(--ink)"
        stroke-width="3"
        stroke-dasharray="3 6"
        stroke-linejoin="round"
      />
    {/if}
    {#if notch}
      <path
        data-part="notch"
        d="M-7 0 L7 0 L0 -9 Z"
        fill={colour}
        transform={notch}
      />
    {/if}
    {#if hp}
      <rect
        data-part="hp"
        x={HP_X}
        y={HP_Y}
        width={HP_WIDTH}
        height={HP_HEIGHT}
        rx="3"
        fill="#000"
        fill-opacity="0.7"
        stroke="#fff"
        stroke-width="1.5"
      />
      <rect
        data-part="hp-fill"
        x={HP_X}
        y={HP_Y}
        width={HP_WIDTH * share}
        height={HP_HEIGHT}
        rx="3"
        fill={hpColour}
      />
    {/if}
    {#each rows as resource, row (row)}
      {@const top = ROW_Y + row * ROW_STEP}
      {#if resource.max <= MAX_PIPS}
        {#each Array.from({ length: resource.max }, (_, i) => i) as i (i)}
          <circle
            data-part="pip"
            data-full={i < resource.value ? "true" : "false"}
            cx={50 + (i - (resource.max - 1) / 2) * PIP_STEP}
            cy={top + PIP_RADIUS}
            r={PIP_RADIUS}
            fill={i < resource.value ? RESOURCE_COLOUR : "#000"}
            fill-opacity={i < resource.value ? 1 : 0.7}
            stroke="#fff"
            stroke-width="1"
          />
        {/each}
      {:else}
        <rect
          data-part="resource-bar"
          x={HP_X}
          y={top + 1}
          width={HP_WIDTH}
          height="4"
          rx="2"
          fill="#000"
          fill-opacity="0.7"
          stroke="#fff"
          stroke-width="1"
        />
        <rect
          data-part="resource-bar-fill"
          x={HP_X}
          y={top + 1}
          width={HP_WIDTH *
            Math.min(1, Math.max(0, resource.value / resource.max))}
          height="4"
          rx="2"
          fill={RESOURCE_COLOUR}
        />
      {/if}
    {/each}
  </svg>
  {#if !look.sprite}
    <span class="content" style:color={ink} data-part="content">
      {#if look.icon}
        <span data-part="icon">
          <Icon name={look.icon} size={size * 0.5} />
        </span>
      {:else}
        <span class="initials" style:font-size="{size * 0.32}px">
          {look.initials}
        </span>
      {/if}
    </span>
  {/if}
  {#if shownBadges.length > 0}
    <span class="badges" data-part="badges">
      {#each shownBadges as badge, i (i)}
        <span title={badge.label}>
          <Badge
            look={badge.look}
            text={badge.count === null ? undefined : String(badge.count)}
            size={Math.max(8, size * 0.24)}
          />
        </span>
      {/each}
      {#if hidden > 0}<span class="more">+{hidden}</span>{/if}
    </span>
  {/if}
</span>

<style>
  .token {
    position: relative;
    display: inline-block;
    flex: none;
    line-height: 0;
  }
  svg {
    overflow: visible;
  }
  .content {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .badges {
    position: absolute;
    top: 0;
    left: 50%;
    display: flex;
    gap: 1px;
    line-height: normal;
    white-space: nowrap;
    pointer-events: none;
    transform: translate(-50%, -45%);
  }
  .more {
    padding: 0 2px;
    font-family: var(--font-sans);
    font-size: 8px;
    font-weight: 700;
    color: var(--paper);
    background: var(--ink);
    border-radius: var(--radius-sm);
  }
  .initials {
    font-family: var(--font-sans);
    font-weight: 700;
    line-height: 1;
  }
</style>
