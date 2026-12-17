<script lang="ts">
  import type { Facing, Team } from "../content/types";
  import Icon from "./Icon.svelte";
  import { inkOn, type ResolvedToken } from "./look";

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
  }

  let { look, team, teamColours, facing = null, size, label }: Props = $props();

  const id = $props.id();

  /** Rotation of the notch, which is drawn pointing up. */
  const TURN: Record<Facing, number> = {
    up: 0,
    right: 90,
    down: 180,
    left: 270,
  };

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
</script>

<span
  class="token"
  role="img"
  aria-label={label}
  style:width="{size}px"
  style:height="{size}px"
>
  <svg viewBox="0 0 100 100" width={size} height={size} aria-hidden="true">
    <path data-part="body" d={body} fill={look.colour} />
    {#if look.sprite}
      <clipPath id="{id}-clip"><path d={body} /></clipPath>
      <image
        data-part="sprite"
        href="/api/assets/{encodeURIComponent(look.sprite)}"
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
    {#if notch}
      <path
        data-part="notch"
        d="M-7 0 L7 0 L0 -9 Z"
        fill={colour}
        transform={notch}
      />
    {/if}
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
  .initials {
    font-family: var(--font-sans);
    font-weight: 700;
    line-height: 1;
  }
</style>
