<script lang="ts">
  import { onDestroy, tick, untrack } from "svelte";
  import { KINDS, kindLabel } from "../kinds";
  import Editor from "../editor/Editor.svelte";
  import { EditorSet } from "../editor/editor.svelte";
  import EditorProperties from "../editor/EditorProperties.svelte";
  import ChangeWatcher from "../library/ChangeWatcher.svelte";
  import DeleteDialog from "../library/DeleteDialog.svelte";
  import LibraryTree from "../library/LibraryTree.svelte";
  import NewDialog from "../library/NewDialog.svelte";
  import type { ChangesSource } from "../replays/replays";
  import { LibraryOperations } from "../library/operations.svelte";
  import OperationNotice from "../library/OperationNotice.svelte";
  import ProblemsPanel from "../library/ProblemsPanel.svelte";
  import RenameDialog from "../library/RenameDialog.svelte";
  import TrashPanel from "../library/TrashPanel.svelte";
  import UsesPanel from "../library/UsesPanel.svelte";
  import { isMac } from "../platform";
  import { battle } from "../play/battle.svelte";
  import PresentationEditorView from "../presentation/PresentationEditor.svelte";
  import { sectionOf, type LookAddress } from "../presentation/rows";
  import ScenarioOutline from "../scenario/ScenarioOutline.svelte";
  import { presentation } from "../presentation/presentation.svelte";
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
    isDefinition,
    PRESENTATION,
    PRESENTATION_FILE,
    TabsState,
    tabDomId,
    tabKey,
    type Tab,
    type TabRef,
  } from "../state/tabs.svelte";
  import { theme } from "../state/theme.svelte";
  import Kbd from "../ui/Kbd.svelte";
  import LoadFailed from "../ui/LoadFailed.svelte";
  import { dialogIsOpen, isEditable } from "../ui/keys";
  import Panel from "../ui/Panel.svelte";
  import BottomPanel from "./BottomPanel.svelte";
  import CloseProjectDialog from "./CloseProjectDialog.svelte";
  import CloseTabDialog from "./CloseTabDialog.svelte";
  import CommandPalette, { type PaletteItem } from "./CommandPalette.svelte";
  import HelpOverlay from "./HelpOverlay.svelte";
  import SplitPane from "./SplitPane.svelte";
  import TabBar from "./TabBar.svelte";
  import TopBar, { type Mode } from "./TopBar.svelte";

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
  let mode: Mode = $state("design");
  let paletteOpen = $state(false);
  let creditsOpen = $state(false);
  let helpOpen = $state(false);
  let settingsOpen = $state(false);
  let bottomTab = $state("problems");
  // Replay with changes, asked from Design or from Play: what it plays again.
  let changesOf: ChangesSource | null = $state(null);
  // One editor per open tab: switching tabs keeps its undo history, and
  // closing the tab saves what it has pending.
  const editors = new EditorSet();
  $effect.pre(() => editors.sync(tabs.list));
  // A change of the project's revision, from a save or from the disk, reaches
  // every editor, which looks at its file.
  $effect(() => editors.onRevision(summary.revision));
  onDestroy(() => void editors.disposeAll());
  // The looks of the board follow the project's files, the studio's own saves
  // and the disk's changes alike. They are forgotten when the workspace goes,
  // however it goes: a project opened again restarts at revision 1, and would
  // otherwise keep the looks it had.
  $effect(() => void presentation.follow(summary.path, summary.revision));
  onDestroy(() => presentation.forget());
  // The battle outlives the switch to Design and back: it ends with the
  // project, or when the user restarts or starts another.
  onDestroy(() => battle.forget());

  // Edits that no save is going to write (a failing save, a file that changed
  // under them) are lost when the page is left: the browser asks first.
  $effect(() => {
    if (!editors.hasStuck) return;
    const guard = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  });

  const ops = new LibraryOperations(tabs, editors);
  let libraryTree: LibraryTree | undefined = $state();

  const entries = $derived(
    new Map(project.library.map((e) => [tabKey(e), e] as const)),
  );
  const tabLabel = (tab: Tab) => {
    if (!isDefinition(tab)) return "Presentation";
    const entry = entries.get(tabKey(tab));
    return entry ? displayName(entry) : tab.id;
  };

  // The actions that work on the editing panels (tabs, the library, the
  // problems) first go back to Design, where the user can see them happen.
  const inDesign = (run: () => void) => () => {
    mode = "design";
    run();
  };

  const items: PaletteItem[] = $derived([
    { id: "action:theme", label: "Switch theme", run: () => theme.cycle() },
    {
      id: "action:presentation",
      label: "Edit presentation",
      run: inDesign(() => tabs.open(PRESENTATION)),
    },
    {
      id: "action:settings",
      label: "Project settings",
      run: () => (settingsOpen = true),
    },
    {
      id: "action:close",
      label: "Close project",
      run: () => void leaveProject(),
    },
    {
      id: "action:problems",
      label: "Show problems",
      run: inDesign(() => {
        layout.open("bottom");
        bottomTab = "problems";
      }),
    },
    {
      id: "action:trash",
      label: "Show trash",
      run: inDesign(() => {
        layout.open("bottom");
        bottomTab = "trash";
      }),
    },
    {
      id: "action:help",
      label: "Keyboard shortcuts",
      run: () => (helpOpen = true),
    },
    {
      id: "action:credits",
      label: "Credits",
      run: () => (creditsOpen = true),
    },
    ...KINDS.map((kind) => ({
      id: `new:${kind}`,
      label: `New ${kindLabel(kind)}`,
      run: inDesign(() => ops.newContent(kind)),
    })),
    ...project.library.flatMap((entry) => {
      const ref = { kind: entry.kind, id: entry.id };
      const subject = `${kindLabel(entry.kind)} ${displayName(entry)}`;
      const key = tabKey(entry);
      return [
        {
          id: `open:${key}`,
          label: `Open ${subject}`,
          detail: entry.id,
          run: inDesign(() => tabs.open(ref)),
        },
        {
          id: `duplicate:${key}`,
          label: `Duplicate ${subject}`,
          detail: entry.id,
          run: inDesign(() => void ops.duplicate(ref)),
        },
        {
          id: `rename:${key}`,
          label: `Rename ${subject}`,
          detail: entry.id,
          run: inDesign(() => ops.rename(ref)),
        },
        {
          id: `delete:${key}`,
          label: `Delete ${subject}`,
          detail: entry.id,
          run: inDesign(() => ops.remove(ref)),
        },
      ];
    }),
  ]);

  // The Properties panel follows the active tab; picking in the library
  // selects without opening.
  const activeKey = $derived(tabs.activeKey);
  $effect(() => {
    void activeKey;
    // Only a change of the active tab counts, not closing another one.
    untrack(() => selection.set(tabs.activeDefinition));
  });
  onDestroy(() => selection.set(null));

  const open = (ref: { kind: string; id: string }) =>
    tabs.open({ kind: ref.kind, id: ref.id });

  // The editor of the active tab, whose properties the right panel shows
  // while the selection is that tab (and not another definition picked in
  // the library).
  const activeEditor = $derived(
    tabs.activeDefinition ? editors.get(tabs.activeDefinition) : undefined,
  );
  const propertiesEditor = $derived(
    activeEditor &&
      selection.current &&
      activeEditor.key === tabKey(selection.current)
      ? activeEditor
      : undefined,
  );

  // Selecting an entry anywhere in the active editor (the board, the outline,
  // the lists) brings its form to Properties, even after a definition was
  // picked in the library.
  $effect(() => {
    void activeEditor?.selections;
    untrack(() => selection.set(tabs.activeDefinition));
  });

  // The look of a definition or of a scenario's unit, in the presentation's
  // tab, which is opened if need be.
  function openLook(address: LookAddress) {
    tabs.open(PRESENTATION);
    editors.ensurePresentation().reveal(address);
  }

  function openDefinitionLook(ref: TabRef) {
    const section = sectionOf(ref.kind);
    if (section !== null) openLook({ section, id: ref.id });
  }

  function openProblem(problem: Problem) {
    if (problem.path === PRESENTATION_FILE) {
      tabs.open(PRESENTATION);
      selection.set(null);
      return;
    }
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

  // An operation that ends a dialog or takes the thing the focus was on
  // leaves it nowhere; it goes to the tabs, or to the library when there are
  // none.
  async function keepFocus() {
    await tick();
    const at = document.activeElement;
    if (at && at !== document.body && at.isConnected) return;
    if (tabs.active) await refocus();
    else libraryTree?.focus();
  }

  // The tab whose close waits for the user: its editor has edits that cannot
  // be saved.
  let closing: Tab | null = $state(null);
  const closingEditor = $derived(closing ? editors.of(closing) : undefined);

  // Closing a tab saves what is pending first. If that does not work, the
  // user decides: the edits would be lost with the tab.
  async function closeTab(tab: Tab) {
    const editor = editors.of(tab);
    if (editor && !editor.saved) {
      await editor.flush();
      if (!editor.saved) {
        closing = tab;
        return;
      }
    }
    tabs.close(tab);
    await refocus();
  }

  // The definitions whose edits would be lost with the project: set when
  // leaving it is waiting for the user.
  let leaving: string[] | null = $state(null);

  // Closing the project (which leads to the picker) saves every editor first. If some cannot be saved, the user decides: the
  // edits would be lost with the workspace.
  async function leaveProject() {
    await editors.flushAll();
    if (!editors.hasStuck) {
      project.close();
      return;
    }
    leaving = editors.stuck.map((editor) => tabLabel(editor.ref));
  }

  function closeActiveTab() {
    if (tabs.active) void closeTab(tabs.active);
  }

  function onkeydown(event: KeyboardEvent) {
    if (
      event.key === "?" &&
      !event.altKey &&
      !event.ctrlKey &&
      !event.metaKey &&
      !dialogIsOpen() &&
      !isEditable(event.target)
    ) {
      event.preventDefault();
      helpOpen = true;
      return;
    }
    if (event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey) {
      // `code`, not `key`: Option changes the character on macOS. Ctrl+W is
      // not usable, the browser keeps it. A held key repeats the event: it
      // must close one tab, not all of them.
      if (
        event.code === "KeyW" &&
        mode === "design" &&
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
</script>

<svelte:window {onkeydown} />

<div class="workspace">
  <TopBar
    projectName={summary.name}
    {mode}
    onmode={(next) => (mode = next)}
    onsettings={() => (settingsOpen = true)}
    onpalette={() => (paletteOpen = true)}
    onhelp={() => (helpOpen = true)}
    onclose={() => void leaveProject()}
  >
    {#snippet note()}
      <ChangeWatcher
        {tabs}
        onclosed={(hadFocus) => {
          if (hadFocus) void refocus();
        }}
      />
    {/snippet}
  </TopBar>

  {#if mode === "play"}
    {#await import("../play/PlayScreen.svelte")}
      <p class="empty">Loading…</p>
    {:then play}
      <play.default
        onchanges={(source) => (changesOf = source)}
        ondesign={() => (mode = "design")}
      />
    {:catch}
      <LoadFailed what="The Play screen" />
    {/await}
  {:else}
    <SplitPane {layout}>
      {#snippet left()}
        <LibraryTree
          bind:this={libraryTree}
          entries={project.library}
          error={project.libraryError}
          onretry={() => void project.refreshLibrary()}
          selected={selection.current}
          onselect={(ref) => selection.set(ref)}
          onopen={open}
          onnew={(kind) => ops.newContent(kind)}
          onduplicate={(ref) => void ops.duplicate(ref).then(keepFocus)}
          onrename={(ref) => ops.rename(ref)}
          ondelete={(ref) => ops.remove(ref)}
        />
        {#if activeEditor?.ref.kind === "scenarios"}
          <ScenarioOutline editor={activeEditor} {entries} onopen={open} />
        {/if}
      {/snippet}

      {#snippet centre()}
        <div class="centre" tabindex="-1" bind:this={centreArea}>
          <TabBar
            bind:this={tabBar}
            tabs={tabs.list}
            activeKey={tabs.activeKey}
            label={tabLabel}
            describe={(tab) =>
              isDefinition(tab)
                ? `${kindLabel(tab.kind)} ${tab.id}`
                : "Presentation"}
            onfocus={(tab) => {
              tabs.focus(tab);
              selection.set(isDefinition(tab) ? tab : null);
            }}
            onclose={(tab) => void closeTab(tab)}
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
                {#if !isDefinition(tab)}
                  {#if editors.presentation}
                    <PresentationEditorView editor={editors.presentation} />
                  {/if}
                {:else}
                  {@const editor = editors.get(tab)}
                  {#if editor}
                    <Editor
                      {editor}
                      onopen={open}
                      onrename={() => ops.rename(tab)}
                      oneditlook={sectionOf(tab.kind) === null
                        ? undefined
                        : () => openDefinitionLook(tab)}
                    />
                  {/if}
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
              <EditorProperties
                editor={propertiesEditor}
                oneditlook={(unit) =>
                  openLook({
                    section: "scenario_units",
                    scenario: propertiesEditor.ref.id,
                    id: unit.id,
                  })}
              />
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
        <BottomPanel
          mode="design"
          problems={project.problems.length}
          bind:selected={bottomTab}
        >
          {#snippet children(id)}
            {#if id === "trash"}
              <TrashPanel
                revision={summary.revision}
                onrestore={(item) =>
                  void ops.restore(item.entry, item.name ?? item.id)}
              />
            {:else if id === "replays"}
              {#await import("../replays/ReplaysPanel.svelte") then panel}
                <panel.default
                  onchanges={(source) => (changesOf = source)}
                  onplay={() => (mode = "play")}
                />
              {:catch}
                <LoadFailed what="The Replays panel" />
              {/await}
            {:else if id === "batch"}
              {#await import("../batch/BatchPanel.svelte") then panel}
                <panel.default onplay={() => (mode = "play")} />
              {:catch}
                <LoadFailed what="The Batch panel" />
              {/await}
            {:else if id === "problems"}
              <ProblemsPanel
                problems={project.problems}
                error={project.problemsError}
                onretry={() => void project.refreshProblems()}
                onopen={openProblem}
              />
            {/if}
          {/snippet}
        </BottomPanel>
      {/snippet}
    </SplitPane>
  {/if}

  {#if changesOf}
    {#await import("../replays/ChangesView.svelte") then view}
      <view.default
        source={changesOf}
        onplay={() => (mode = "play")}
        onclose={() => (changesOf = null)}
      />
    {:catch}
      <LoadFailed what="The changes view" />
    {/await}
  {/if}

  {#if closing && closingEditor}
    <CloseTabDialog
      name={tabLabel(closing)}
      reason={closingEditor.saveError ?? "it is still saving"}
      onkeep={() => (closing = null)}
      ondiscard={() => {
        if (closing) tabs.close(closing);
        closing = null;
        void refocus();
      }}
    />
  {/if}

  {#if leaving}
    <CloseProjectDialog
      names={leaving}
      onkeep={() => (leaving = null)}
      ondiscard={() => project.close()}
    />
  {/if}

  <OperationNotice message={ops.message} ondismiss={() => ops.dismiss()} />

  {#if ops.dialog}
    {@const dialog = ops.dialog}
    {#if dialog.type === "new"}
      <NewDialog
        kind={dialog.kind}
        oncreated={(ref) => {
          ops.created(ref);
          void keepFocus();
        }}
        onclose={() => ops.closeDialog()}
      />
    {:else if dialog.type === "rename"}
      <RenameDialog
        ref={dialog.ref}
        flush={() => ops.flush([dialog.ref, PRESENTATION])}
        rename={async (newId, files) => {
          await ops.applyRename(dialog.ref, newId, files);
          void keepFocus();
        }}
        onclose={() => ops.closeDialog()}
      />
    {:else}
      <DeleteDialog
        ref={dialog.ref}
        flush={() => ops.flush([dialog.ref])}
        ondeleted={(ref, entry) => {
          ops.deleted(ref, entry);
          void keepFocus();
        }}
        onopen={(ref) => {
          ops.closeDialog();
          open(ref);
        }}
        onclose={() => ops.closeDialog()}
      />
    {/if}
  {/if}

  {#if settingsOpen}
    {#await import("./ProjectSettings.svelte") then settings}
      <settings.default onclose={() => (settingsOpen = false)} />
    {:catch}
      <LoadFailed what="The project settings" />
    {/await}
  {/if}

  {#if creditsOpen}
    {#await import("../presentation/CreditsDialog.svelte") then credits}
      <credits.default onclose={() => (creditsOpen = false)} />
    {:catch}
      <LoadFailed what="The credits" />
    {/await}
  {/if}

  <CommandPalette bind:open={paletteOpen} {items} />
  <HelpOverlay bind:open={helpOpen} />
</div>

<style>
  .workspace {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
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
