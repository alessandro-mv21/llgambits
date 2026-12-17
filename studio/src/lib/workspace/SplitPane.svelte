<script lang="ts">
  import type { Snippet } from "svelte";
  import { DIVIDER } from "../layout";
  import type { LayoutState } from "../state/layout.svelte";
  import Divider from "./Divider.svelte";

  interface Props {
    layout: LayoutState;
    /** Left panel. */
    left: Snippet;
    /** The centre, above the bottom panel. */
    centre: Snippet;
    /** Right panel. */
    right: Snippet;
    /** Bottom panel, under the centre. */
    bottom: Snippet;
  }

  let { layout, left, centre, right, bottom }: Props = $props();

  // The size of the area the panels share; the layout limits itself to it.
  let width = $state(0);
  let height = $state(0);
  $effect(() => {
    if (width > 0 && height > 0) layout.resize(width, height);
  });

  const shown = $derived(layout.shown);
  const size = (panel: "left" | "right" | "bottom") =>
    shown[`${panel}Open`] ? shown[panel] : 0;
</script>

<div
  class="split"
  bind:clientWidth={width}
  bind:clientHeight={height}
  style:--left="{size('left')}px"
  style:--right="{size('right')}px"
  style:--bottom="{size('bottom')}px"
  style:--divider="{DIVIDER}px"
>
  <div class="area left" hidden={!shown.leftOpen}>{@render left()}</div>
  <div class="area dl">
    <Divider
      orientation="vertical"
      label="Resize the left panel"
      value={size("left")}
      max={layout.max("left")}
      growth={1}
      onsize={(s) => layout.setSize("left", s)}
      ontoggle={() => layout.toggle("left")}
    />
  </div>
  <div class="area centre">{@render centre()}</div>
  <div class="area dh">
    <Divider
      orientation="horizontal"
      label="Resize the bottom panel"
      value={size("bottom")}
      max={layout.max("bottom")}
      growth={-1}
      onsize={(s) => layout.setSize("bottom", s)}
      ontoggle={() => layout.toggle("bottom")}
    />
  </div>
  <div class="area bottom" hidden={!shown.bottomOpen}>{@render bottom()}</div>
  <div class="area dr">
    <Divider
      orientation="vertical"
      label="Resize the right panel"
      value={size("right")}
      max={layout.max("right")}
      growth={-1}
      onsize={(s) => layout.setSize("right", s)}
      ontoggle={() => layout.toggle("right")}
    />
  </div>
  <div class="area right" hidden={!shown.rightOpen}>{@render right()}</div>
</div>

<style>
  .split {
    display: grid;
    grid-template-columns:
      var(--left) var(--divider) minmax(0, 1fr) var(--divider)
      var(--right);
    grid-template-rows: minmax(0, 1fr) var(--divider) var(--bottom);
    grid-template-areas:
      "left dl centre dr right"
      "left dl dh dr right"
      "left dl bottom dr right";
    height: 100%;
    min-height: 0;
  }
  .area {
    min-width: 0;
    min-height: 0;
    overflow: auto;
  }
  .area[hidden] {
    display: none;
  }
  .left {
    grid-area: left;
  }
  .dl {
    grid-area: dl;
    overflow: visible;
  }
  .centre {
    grid-area: centre;
    /* The tab bar is sticky: what is scrolled to stays clear of it. */
    scroll-padding-top: var(--tabbar-height);
  }
  .dh {
    grid-area: dh;
    overflow: visible;
  }
  .bottom {
    grid-area: bottom;
  }
  .dr {
    grid-area: dr;
    overflow: visible;
  }
  .right {
    grid-area: right;
  }
</style>
