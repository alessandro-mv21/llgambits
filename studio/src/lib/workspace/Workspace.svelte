<script lang="ts">
  import { tick } from "svelte";
  import { kindLabel } from "../kinds";
  import { browserSessionStorage } from "../storage";
  import { LayoutState } from "../state/layout.svelte";
  import {
    displayName,
    project,
    type ProjectSummary,
  } from "../state/project.svelte";
  import {
    TabsState,
    tabDomId,
    tabKey,
    type TabRef,
  } from "../state/tabs.svelte";
  import { theme } from "../state/theme.svelte";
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

  // Closing a tab destroys the focused button; the focus goes to the tab that
  // becomes active, or to the centre area when none is left.
  async function closeActiveTab() {
    tabs.closeActive();
    await tick();
    if (!tabBar?.focusActive()) centreArea?.focus();
  }

  function onkeydown(event: KeyboardEvent) {
    if (event.altKey && !event.ctrlKey && !event.metaKey && !event.shiftKey) {
      // `code`, not `key`: Option changes the character on macOS. Ctrl+W is
      // not usable, the browser keeps it.
      if (event.code === "KeyW" && tabs.active && !dialogIsOpen()) {
        event.preventDefault();
        void closeActiveTab();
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

  <!--
    The four slots of the workspace. Replace the placeholder inside a snippet
    with the real component; `tabs`, `layout` and `project` hold the state.
  -->
  <SplitPane {layout}>
    {#snippet left()}
      <div class="pane">
        <Panel label="Library">
          <!-- Placeholder: the library tree. -->
          <ul class="counts">
            {#each Object.entries(summary.counts) as [kind, count] (kind)}
              <li>{count} {kind}</li>
            {/each}
          </ul>
        </Panel>
      </div>
    {/snippet}

    {#snippet centre()}
      <div class="centre" tabindex="-1" bind:this={centreArea}>
        <TabBar
          bind:this={tabBar}
          tabs={tabs.list}
          activeKey={tabs.activeKey}
          label={tabLabel}
          describe={(tab) => `${kindLabel(tab.kind)} ${tab.id}`}
          onfocus={(tab) => tabs.focus(tab)}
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
            <!-- Placeholder: the definition view. -->
            <h2>{tabLabel(tab)}</h2>
            <p>
              {kindLabel(tab.kind)} <code>{tab.id}</code>
              <br />
              <code>
                {entries.get(tabKey(tab))?.path ?? "not in the library"}
              </code>
            </p>
          </div>
        {:else}
          <p class="empty">
            Nothing is open. Open a definition from the library, or press
            <kbd>Ctrl+K</kbd> to search.
          </p>
        {/if}
      </div>
    {/snippet}

    {#snippet right()}
      <div class="pane">
        <Panel label="Properties">
          <!-- Placeholder: uses and used by. -->
          <p class="empty">Open a definition to see what it uses.</p>
        </Panel>
      </div>
    {/snippet}

    {#snippet bottom()}
      <BottomPanel problems={summary.problems} bind:selected={bottomTab}>
        <!-- Placeholder: the list of problems. -->
        <p class="empty">
          {summary.problems === 0
            ? "No problems."
            : `${summary.problems} problems in the project.`}
        </p>
      </BottomPanel>
    {/snippet}
  </SplitPane>

  <CommandPalette bind:open={paletteOpen} {items} />
</div>

<style>
  .workspace {
    display: grid;
    grid-template-rows: auto minmax(0, 1fr);
    height: 100vh;
  }
  .pane {
    padding: var(--space-2);
  }
  .counts {
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: var(--text-sm);
  }
  .centre {
    min-width: 0;
  }
  .content {
    padding: var(--space-4);
  }
  .empty {
    margin: 0;
    padding: var(--space-3);
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
