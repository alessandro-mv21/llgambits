<script lang="ts">
  import { onMount, untrack } from "svelte";
  import { api, unwrap } from "../api/client";
  import { kindLabel } from "../kinds";
  import { project } from "../state/project.svelte";
  import { tabKey, type TabsState } from "../state/tabs.svelte";
  import { Poller } from "./watch";

  interface Props {
    /** The open tabs; the ones whose file is gone get closed. */
    tabs: TabsState;
    /** Milliseconds between two looks at the project's revision. */
    interval?: number;
  }

  let { tabs, interval = 2000 }: Props = $props();

  /** True after a reload caused by a change on disk. */
  let reloaded = $state(false);
  /** Tabs closed because their file is gone. */
  let closed: string[] = $state([]);

  const message = $derived(
    [
      reloaded ? "Files changed on disk: reloaded." : "",
      closed.length > 0
        ? `Closed, no longer on disk: ${closed.join(", ")}.`
        : "",
    ]
      .filter((part) => part !== "")
      .join(" "),
  );

  // The note goes away on its own.
  $effect(() => {
    if (message === "") return;
    const timer = setTimeout(() => {
      reloaded = false;
      closed = [];
    }, 8000);
    return () => clearTimeout(timer);
  });

  // A tab whose file is not in the library any more is closed. This also
  // catches a tab restored for a file deleted while the studio was closed.
  // Nothing is closed before the library has been loaded once.
  $effect(() => {
    if (!project.libraryLoaded) return;
    const known = new Set(project.library.map(tabKey));
    const gone = tabs.list.filter((tab) => !known.has(tabKey(tab)));
    if (gone.length === 0) return;
    untrack(() => {
      for (const tab of gone) tabs.close(tab);
      closed = [
        ...closed,
        ...gone.map((tab) => `${kindLabel(tab.kind)} ${tab.id}`),
      ];
    });
  });

  async function check(): Promise<void> {
    const known = project.summary;
    if (!known) return;
    let revision: number;
    try {
      revision = (await unwrap(api.GET("/api/project/revision"))).revision;
    } catch {
      // The server is busy or gone: the next look tries again.
      return;
    }
    if (project.summary?.path !== known.path || revision === known.revision) {
      return;
    }
    let fresh;
    try {
      fresh = await unwrap(api.GET("/api/project"));
    } catch {
      return;
    }
    if (project.summary?.path !== known.path) return;
    if (fresh.path !== known.path) {
      // The server has another project open now: start over with it.
      project.enter(fresh);
      return;
    }
    const [library, problems] = await Promise.all([
      project.refreshLibrary(),
      project.refreshProblems(),
    ]);
    if (project.summary?.path !== known.path) return;
    // The new revision goes last: the open definitions load again with it.
    project.summary = fresh;
    if (library && problems) reloaded = true;
  }

  onMount(() => {
    const poller = new Poller({
      interval,
      check,
      visible: () => document.visibilityState === "visible",
    });
    poller.start();
    return () => poller.stop();
  });
</script>

<!-- Always in the page, so that a screen reader announces what it gets. -->
<p class="note" role="status" hidden={message === ""}>{message}</p>

<style>
  .note {
    position: fixed;
    right: var(--space-4);
    bottom: var(--space-4);
    z-index: 10;
    max-width: 24rem;
    margin: 0;
    padding: var(--space-2) var(--space-3);
    font-size: var(--text-sm);
    color: var(--ink-muted);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
  }
</style>
