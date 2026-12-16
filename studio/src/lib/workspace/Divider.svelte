<script lang="ts">
  interface Props {
    /** `vertical` separates areas side by side, `horizontal` stacked ones. */
    orientation: "vertical" | "horizontal";
    /** Accessible name, e.g. "Resize the left panel". */
    label: string;
    /** Size in pixels of the panel the divider controls; 0 when collapsed. */
    value: number;
    /** Largest size of that panel. */
    max: number;
    /**
     * +1 when moving the divider right or down makes the panel bigger, -1
     * when it makes it smaller.
     */
    growth: 1 | -1;
    /** Asks for a new size of the panel, in pixels. */
    onsize: (size: number) => void;
    /** Asks to collapse the panel, or open it if collapsed. */
    ontoggle: () => void;
  }

  let { orientation, label, value, max, growth, onsize, ontoggle }: Props =
    $props();

  const STEP = 16;
  const vertical = $derived(orientation === "vertical");
  let dragging = $state(false);
  let start = 0;
  let startValue = 0;

  function coordinate(event: PointerEvent): number {
    return vertical ? event.clientX : event.clientY;
  }

  function onpointerdown(event: PointerEvent) {
    // A collapsed panel opens with a double click or Enter, not by dragging.
    if (event.button !== 0 || value === 0) return;
    event.preventDefault();
    (event.currentTarget as HTMLElement).focus();
    (event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId);
    dragging = true;
    start = coordinate(event);
    startValue = value;
  }

  function onpointermove(event: PointerEvent) {
    if (!dragging) return;
    onsize(startValue + growth * (coordinate(event) - start));
  }

  function onpointerup() {
    dragging = false;
  }

  function onkeydown(event: KeyboardEvent) {
    if (event.key === "Enter") {
      event.preventDefault();
      ontoggle();
      return;
    }
    const towards = vertical
      ? { ArrowRight: 1, ArrowLeft: -1 }[event.key]
      : { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (towards === undefined || value === 0) return;
    event.preventDefault();
    onsize(value + growth * towards * STEP);
  }
</script>

<!-- A focusable separator is the WAI-ARIA window splitter: it is interactive. -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
<div
  class="divider {orientation}"
  class:dragging
  role="separator"
  tabindex="0"
  aria-label={label}
  aria-orientation={orientation}
  aria-valuenow={value}
  aria-valuemin={0}
  aria-valuemax={max}
  title="Drag or use the arrow keys to resize; double click or Enter to collapse"
  {onpointerdown}
  {onpointermove}
  {onpointerup}
  onpointercancel={onpointerup}
  ondblclick={ontoggle}
  {onkeydown}
></div>

<style>
  .divider {
    position: relative;
    width: 100%;
    height: 100%;
    touch-action: none;
    background: transparent;
  }
  .divider::after {
    content: "";
    position: absolute;
    background: var(--rule);
  }
  .vertical {
    cursor: col-resize;
  }
  .vertical::after {
    inset: 0 auto 0 50%;
    width: var(--rule-width);
  }
  .horizontal {
    cursor: row-resize;
  }
  .horizontal::after {
    inset: 50% 0 auto 0;
    height: var(--rule-width);
  }
  .divider:hover::after,
  .dragging::after {
    background: var(--accent);
  }
  .divider:focus-visible {
    outline-offset: -2px;
  }
</style>
