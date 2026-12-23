<script lang="ts" module>
  /** What the workspace is for: editing the project, or playing a battle on it. */
  export type Mode = "design" | "play";
</script>

<script lang="ts">
  import CircleQuestionMark from "@lucide/svelte/icons/circle-question-mark";
  import Search from "@lucide/svelte/icons/search";
  import Monitor from "@lucide/svelte/icons/monitor";
  import Moon from "@lucide/svelte/icons/moon";
  import Sun from "@lucide/svelte/icons/sun";
  import type { Snippet } from "svelte";
  import { isMac } from "../platform";
  import { ACCENTS, type AccentName } from "../palette";
  import { accent, theme } from "../state/theme.svelte";
  import Button from "../ui/Button.svelte";
  import IconButton from "../ui/IconButton.svelte";
  import Kbd from "../ui/Kbd.svelte";

  interface Props {
    projectName: string;
    mode: Mode;
    onmode: (mode: Mode) => void;
    /** Opens the project's settings; the name is the button for it. */
    onsettings: () => void;
    onpalette: () => void;
    /** Opens the list of shortcuts. */
    onhelp: () => void;
    onclose: () => void;
    /** Fills the free space between the mode switch and the buttons. */
    note?: Snippet;
  }

  let {
    projectName,
    mode,
    onmode,
    onsettings,
    onpalette,
    onhelp,
    onclose,
    note,
  }: Props = $props();

  const names = Object.keys(ACCENTS) as AccentName[];
  let swatches: HTMLButtonElement[] = $state([]);

  /** Arrow keys move to the next or previous swatch and choose it. */
  function onswatchkey(event: KeyboardEvent, index: number) {
    const step =
      event.key === "ArrowRight" || event.key === "ArrowDown"
        ? 1
        : event.key === "ArrowLeft" || event.key === "ArrowUp"
          ? -1
          : 0;
    if (step === 0) return;
    event.preventDefault();
    const target = (index + step + names.length) % names.length;
    accent.set(names[target]);
    swatches[target]?.focus();
  }
</script>

<header>
  <h1>
    <button
      type="button"
      class="name"
      aria-label="Project settings, {projectName}"
      title="Project settings"
      onclick={onsettings}
    >
      {projectName}
    </button>
  </h1>
  <div class="mode" role="group" aria-label="Mode">
    <Button
      variant="quiet"
      aria-pressed={mode === "design"}
      onclick={() => onmode("design")}
    >
      Design
    </Button>
    <Button
      variant="quiet"
      aria-pressed={mode === "play"}
      onclick={() => onmode("play")}
    >
      Play
    </Button>
  </div>
  <div class="spacer">{@render note?.()}</div>
  <Button variant="quiet" onclick={onpalette}>
    <Search size={16} aria-hidden="true" />
    Commands
    <Kbd>{isMac ? "Cmd+K" : "Ctrl+K"}</Kbd>
  </Button>
  <IconButton
    icon={CircleQuestionMark}
    label="Keyboard shortcuts"
    aria-keyshortcuts="?"
    onclick={onhelp}
  />
  <div class="theme" role="group" aria-label="Theme">
    <IconButton
      icon={Monitor}
      label="Follow the system theme"
      onclick={() => theme.set("system")}
      aria-pressed={theme.choice === "system"}
    />
    <IconButton
      icon={Sun}
      label="Light theme"
      onclick={() => theme.set("light")}
      aria-pressed={theme.choice === "light"}
    />
    <IconButton
      icon={Moon}
      label="Dark theme"
      onclick={() => theme.set("dark")}
      aria-pressed={theme.choice === "dark"}
    />
  </div>
  <div class="accent" role="radiogroup" aria-label="Accent">
    {#each names as name, index (name)}
      <button
        bind:this={swatches[index]}
        type="button"
        role="radio"
        class="swatch"
        aria-checked={accent.name === name}
        aria-label={ACCENTS[name].label}
        title={ACCENTS[name].label}
        tabindex={accent.name === name ? 0 : -1}
        style:--swatch-light={ACCENTS[name].light.accent}
        style:--swatch-dark={ACCENTS[name].dark.accent}
        onclick={() => accent.set(name)}
        onkeydown={(event) => onswatchkey(event, index)}
      ></button>
    {/each}
  </div>
  <Button variant="quiet" onclick={onclose}>Close project</Button>
</header>

<style>
  header {
    display: flex;
    align-items: center;
    gap: var(--space-3);
    padding: var(--space-1) var(--space-3);
    border-bottom: var(--rule-width) solid var(--rule);
  }
  h1 {
    min-width: 0;
    margin: 0;
    overflow: hidden;
    font-size: var(--text-lg);
  }
  /* A long project name gives way to the buttons instead of wrapping them. */
  header :global(button) {
    white-space: nowrap;
  }
  .name {
    display: block;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    padding: var(--space-1) var(--space-2);
    font: inherit;
    color: inherit;
    cursor: pointer;
    background: transparent;
    border: var(--rule-width) solid transparent;
    border-radius: var(--radius-md);
  }
  .name:hover {
    background: var(--sunken);
    border-color: var(--rule);
  }
  .mode,
  .theme,
  .accent {
    display: flex;
    gap: var(--space-1);
  }
  .accent {
    align-items: center;
  }
  /* A square of the accent's colour in the current theme; the checked one is
     framed in ink. */
  .swatch {
    width: 20px;
    height: 20px;
    padding: 0;
    cursor: pointer;
    background: var(--swatch-light);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-sm);
  }
  :global(:root[data-theme="dark"]) .swatch {
    background: var(--swatch-dark);
  }
  .swatch[aria-checked="true"] {
    border: 2px solid var(--ink);
    outline: 2px solid var(--paper);
    outline-offset: -4px;
  }
  .swatch:focus-visible {
    outline: 2px solid var(--ink);
    outline-offset: 2px;
  }
  .spacer {
    flex: 1 1 10rem;
    min-width: 0;
  }
  .mode :global([aria-pressed="true"]),
  .theme :global([aria-pressed="true"]) {
    background: var(--sunken);
    border-color: var(--border);
  }
</style>
