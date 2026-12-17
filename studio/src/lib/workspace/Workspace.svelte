<script lang="ts">
  import { onDestroy, tick, untrack } from "svelte";
  import { kindLabel } from "../kinds";
  import Editor from "../editor/Editor.svelte";
  import { EditorSet } from "../editor/editor.svelte";
  import EditorProperties from "../editor/EditorProperties.svelte";
  import ChangeWatcher from "../library/ChangeWatcher.svelte";
  import LibraryTree from "../library/LibraryTree.svelte";
  import ProblemsPanel from "../library/ProblemsPanel.svelte";
  import UsesPanel from "../library/UsesPanel.svelte";
  import { isMac } from "../platform";
  import { browserSessionStorage } from "../storage";
  import { LayoutState } from "../state/layout.svelte";
  import {
    displayName,
    project,
    type Problem,
    type ProjectSummary,
  } from "../state/project.svelte";
  import { selection } from "../state/selection.svelte";
  import {
    TabsState,
    tabDomId,
    tabKey,
    type TabRef,
  } from "../state/tabs.svelte";
  import { theme } from "../state/theme.svelte";
  import Kbd from "../ui/Kbd.svelte";
  import Panel from "../ui/Panel.svelte";
  import BottomPanel from "./BottomPanel.svelte";
  import CommandPalette, { type PaletteItem } from "./CommandPalette.svelte";
  import SplitPane from "./SplitPane.svelte";
  import TabBar from "./TabBar.svelte";
  import TopBar from "./TopBar.svelte";

  interface Props {
    /** The open project. `App` re-creates the workspace for another project. */
    summary: ProjectSummary;
  }

  let { summary }: Props = $props();

  // Tabs and layout belong to one project, told apart by its path. The server
  // restarts its revision at 1 for every project it opens, so the revision
  // cannot tell them apart.
  // svelte-ignore state_referenced_locally
  const scope = summary.path;
  const tabs = new TabsState(browserSessionStorage(), scope);
  const layout = new LayoutState(scope);

  let tabBar: TabBar | undefined = $state();
  let centreArea: HTMLElement | undefined = $state();
  let paletteOpen = $state(false);
  let bottomTab = $state("problems");
  // One editor per open tab: switching tabs keeps its undo history, and
  // closing the tab saves what it has pending.
  const editors = new EditorSet();
  $effect.pre(() => editors.sync(tabs.list));
  // A change of the project's revision, from a save or from the disk, reaches
  // every editor, which looks at its file.
  $effect(() => editors.onRevision(summary.revision));
  onDestroy(() => void editors.disposeAll());

  const entries = $derived(
    new Map(project.library.map((e) => [tabKey(e), e] as const)),
  );
  const tabLabel = (tab: TabRef) => {
    const entry = entries.get(tabKey(tab));
    return entry ? displayName(entry) : tab.id;
  };

  const items: PaletteItem[] = $derived([
    { id: "action:theme", label: "Switch theme", run: () => theme.cycle() },
    { id: "action:close", label: "Close project", run: () => project.close() },
    {
      id: "action:problems",
      label: "Show problems",
      run: () => {
        layout.open("bottom");
        bottomTab = "problems";
      },
    },
    ...project.library.map((entry) => ({
      id: `open:${tabKey(entry)}`,
      label: `Open ${kindLabel(entry.kind)} ${displayName(entry)}`,
      detail: entry.id,
      run: () => tabs.open({ kind: entry.kind, id: entry.id }),
    })),
  ]);

  // The Properties panel follows the active tab; picking in the library
  // selects without opening.
  const activeKey = $derived(tabs.activeKey);
  $effect(() => {
    void activeKey;
    // Only a change of the active tab counts, not closing another one.
    untrack(() => selection.set(tabs.active));
  });
  onDestroy(() => selection.set(null));

  const open = (ref: { kind: string; id: string }) =>
    tabs.open({ kind: ref.kind, id: ref.id });

  // The editor of the active tab, whose properties the right panel shows
  // while the selection is that tab (and not another definition picked in
  // the library).
  const activeEditor = $derived(
    tabs.active ? editors.get(tabs.active) : undefined,
  );
  const propertiesEditor = $derived(
    activeEditor &&
      selection.current &&
      activeEditor.key === tabKey(selection.current)
      ? activeEditor
      : undefined,
  );

  function openProblem(problem: Problem) {
    if (problem.kind === null || problem.id === null) return;
    const ref = { kind: problem.kind, id: problem.id };
    tabs.open(ref);
    selection.set(ref);
    layout.open("right");
    editors.ensure(ref)?.reveal(problem.field);
  }

  // Closing a tab destroys the focused button; the focus goes to the tab that
  // becomes active, or to the centre area when none is left.
  async function refocus() {
    await tick();
    if (!tabBar?.focusActive()) centreArea?.focus();
  }

  function closeActiveTab() {
    tabs.closeActive();
    void refocus();
  }

  // Inputs that are not for typing text; Alt+W is fine on them.
  const NOT_TEXT = [
    "checkbox",
    "radio",
    "button",
    "submit",
    "reset",
    "image",
    "file",
    "range",
    "color",
  ];

  // Controls that take text: Alt+W is not for them.
  const isEditable = (target: EventTarget | null) =>
    target instanceof HTMLElement &&
    (target.isContentEditable ||
      target.closest("textarea, select") !== null ||
      (target instanceof HTMLInputElement && !NOT_TEXT.includes(target.type)));

  function onkeydown(event: KeyboardEvent) {
    if (event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey) {
      // `code`, not `key`: Option changes the character on macOS. Ctrl+W is
      // not usable, the browser keeps it. A held key repeats the event: it
      // must close one tab, not all of them.
      if (
        event.code === "KeyW" &&
        !event.repeat &&
        tabs.active &&
        !dialogIsOpen() &&
        !isEditable(event.target)
      ) {
        event.preventDefault();
        closeActiveTab();
      }
      return;
    }
    if (
      (event.ctrlKey || event.metaKey) &&
      !event.altKey &&
      !event.shiftKey &&
      event.key.toLowerCase() === "k"
    ) {
      event.preventDefault();
      paletteOpen = !paletteOpen;
    }
  }

  const dialogIsOpen = () => document.querySelector("dialog[open]") !== null;
</script>

<svelte:window {onkeydown} />

<div class="workspace">
  <TopBar
    projectName={summary.name}
    onpalette={() => (paletteOpen = true)}
    onclose={() => project.close()}
  />

  <SplitPane {layout}>
    {#snippet left()}
      <LibraryTree
        entries={project.library}
        error={project.libraryError}
        onretry={() => void project.refreshLibrary()}
        selected={selection.current}
        onselect={(ref) => selection.set(ref)}
        onopen={open}
      />
    {/snippet}

    {#snippet centre()}
      <div class="centre" tabindex="-1" bind:this={centreArea}>
        <TabBar
          bind:this={tabBar}
          tabs={tabs.list}
          activeKey={tabs.activeKey}
          label={tabLabel}
          describe={(tab) => `${kindLabel(tab.kind)} ${tab.id}`}
          onfocus={(tab) => {
            tabs.focus(tab);
            selection.set(tab);
          }}
          onclose={(tab) => tabs.close(tab)}
          onempty={() => centreArea?.focus()}
        />
        {#if tabs.active}
          {@const tab = tabs.active}
          <div
            class="content"
            role="tabpanel"
            id="{tabDomId(tab)}-panel"
            aria-labelledby={tabDomId(tab)}
            tabindex="0"
          >
            {#key tabKey(tab)}
              {@const editor = editors.get(tab)}
              {#if editor}
                <Editor {editor} onopen={open} />
              {/if}
            {/key}
          </div>
        {:else}
          <p class="empty">
            Nothing is open. Open a definition from the library, or press
            <Kbd>{isMac ? "Cmd+K" : "Ctrl+K"}</Kbd> to search.
          </p>
        {/if}
      </div>
    {/snippet}

    {#snippet right()}
      <aside aria-label="Properties">
        <Panel label="Properties">
          {#if propertiesEditor}
            <EditorProperties editor={propertiesEditor} />
          {:else}
            <UsesPanel
              selected={selection.current}
              {entries}
              revision={summary.revision}
              onopen={open}
            />
          {/if}
        </Panel>
      </aside>
    {/snippet}

    {#snippet bottom()}
      <BottomPanel problems={project.problems.length} bind:selected={bottomTab}>
        <ProblemsPanel
          problems={project.problems}
          error={project.problemsError}
          onretry={() => void project.refreshProblems()}
          onopen={openProblem}
        />
      </BottomPanel>
    {/snippet}
  </SplitPane>

  <ChangeWatcher
    {tabs}
    onclosed={(hadFocus) => {
      if (hadFocus) void refocus();
    }}
  />

  <CommandPalette bind:open={paletteOpen} {items} />
</div>

<style>
  .workspace {
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    height: 100vh;
  }
  .centre {
    min-width: 0;
  }
  .content {
    padding: var(--space-4);
  }
  aside {
    padding: var(--space-2);
  }
  .empty {
    margin: 0;
    padding: var(--space-3);
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
