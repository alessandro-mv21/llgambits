<script lang="ts">
  import X from "@lucide/svelte/icons/x";
  import { tick } from "svelte";
  import { isMac } from "../platform";
  import { tabDomId, tabKey, type Tab } from "../state/tabs.svelte";

  interface Props {
    tabs: Tab[];
    /** Key of the active tab. */
    activeKey: string | null;
    /** Text of a tab. */
    label: (tab: Tab) => string;
    /** Longer description of a tab, for its tooltip. */
    describe: (tab: Tab) => string;
    onfocus: (tab: Tab) => void;
    onclose: (tab: Tab) => void;
    /** Called when the last tab was closed from the keyboard; take the focus. */
    onempty?: () => void;
  }

  let { tabs, activeKey, label, describe, onfocus, onclose, onempty }: Props =
    $props();

  let buttons: Record<string, HTMLButtonElement | undefined> = {};

  /**
   * Moves focus to the active tab; false when there is none. Closing a tab
   * destroys the focused button, so the focus is given back after it.
   */
  export function focusActive(): boolean {
    const button = activeKey === null ? undefined : buttons[activeKey];
    button?.focus();
    return button !== undefined;
  }

  const closeShortcut = isMac ? "Option+W" : "Alt+W";

  async function closeFromKeyboard(tab: Tab) {
    onclose(tab);
    await tick();
    if (!focusActive()) onempty?.();
  }

  function onkeydown(event: KeyboardEvent, index: number) {
    if (event.key === "Delete") {
      event.preventDefault();
      void closeFromKeyboard(tabs[index]);
      return;
    }
    const last = tabs.length - 1;
    const target =
      event.key === "ArrowRight"
        ? index === last
          ? 0
          : index + 1
        : event.key === "ArrowLeft"
          ? index === 0
            ? last
            : index - 1
          : event.key === "Home"
            ? 0
            : event.key === "End"
              ? last
              : null;
    if (target === null) return;
    event.preventDefault();
    onfocus(tabs[target]);
    buttons[tabKey(tabs[target])]?.focus();
  }

  // A middle click closes a tab; pressing it must not start autoscroll.
  function onmousedown(event: MouseEvent) {
    if (event.button === 1) event.preventDefault();
  }
  function onauxclick(event: MouseEvent, tab: Tab) {
    if (event.button !== 1) return;
    event.preventDefault();
    onclose(tab);
  }
</script>

<div class="bar" role="tablist" aria-label="Open definitions">
  {#each tabs as tab, index (tabKey(tab))}
    {@const active = tabKey(tab) === activeKey}
    <div class="tab" class:active>
      <button
        bind:this={buttons[tabKey(tab)]}
        type="button"
        role="tab"
        id={tabDomId(tab)}
        aria-selected={active}
        aria-controls="{tabDomId(tab)}-panel"
        tabindex={active ? 0 : -1}
        title={describe(tab)}
        onclick={() => onfocus(tab)}
        onkeydown={(event) => onkeydown(event, index)}
        {onmousedown}
        onauxclick={(event) => onauxclick(event, tab)}
      >
        {label(tab)}
      </button>
      <!-- Not a tab stop: the keyboard closes a tab with Delete or Alt+W. -->
      <button
        type="button"
        class="close"
        tabindex="-1"
        aria-label="Close {label(tab)}"
        title={active
          ? `Close ${label(tab)} (${closeShortcut})`
          : `Close ${label(tab)}`}
        onclick={() => onclose(tab)}
      >
        <X size={14} aria-hidden="true" />
      </button>
    </div>
  {/each}
</div>

<style>
  /* The bar stays at the top of the centre while its content scrolls under it;
     the centre keeps `scroll-padding-top` as high as the bar, so that what is
     scrolled to is not left under it. */
  .bar {
    position: sticky;
    top: 0;
    z-index: 1;
    box-sizing: border-box;
    min-height: var(--tabbar-height);
    display: flex;
    overflow-x: auto;
    background: var(--paper);
    border-bottom: var(--rule-width) solid var(--rule);
  }
  .tab {
    display: flex;
    align-items: center;
    flex: none;
    margin-bottom: -1px;
    border-bottom: 2px solid transparent;
    border-radius: var(--radius-sm) var(--radius-sm) 0 0;
  }
  .tab.active {
    border-bottom-color: var(--accent);
    background: var(--surface);
  }
  [role="tab"] {
    padding: var(--space-2) var(--space-1) var(--space-2) var(--space-3);
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink-muted);
    background: transparent;
    border: 0;
    cursor: pointer;
  }
  .active [role="tab"] {
    color: var(--ink);
    font-weight: 600;
  }
  [role="tab"]:hover {
    color: var(--ink);
  }
  .close {
    display: inline-flex;
    padding: var(--space-1);
    margin-right: var(--space-1);
    color: var(--ink-muted);
    background: transparent;
    border: 0;
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  .close:hover {
    color: var(--ink);
    background: var(--sunken);
  }
</style>
