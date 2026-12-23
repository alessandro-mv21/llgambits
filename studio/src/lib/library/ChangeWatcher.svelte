<script lang="ts">
  import X from "@lucide/svelte/icons/x";
  import { onMount, untrack } from "svelte";
  import { api, ApiError, unwrap } from "../api/client";
  import { kindLabel } from "../kinds";
  import { project } from "../state/project.svelte";
  import {
    isDefinition,
    tabDomId,
    tabKey,
    type TabsState,
  } from "../state/tabs.svelte";
  import IconButton from "../ui/IconButton.svelte";
  import Notice from "../ui/Notice.svelte";
  import { Poller } from "./watch";

  interface Props {
    /** The open tabs; the ones whose file is gone get closed. */
    tabs: TabsState;
    /**
     * Called after tabs were closed because their file is gone. `hadFocus` is
     * true when the keyboard focus was in one of them, which leaves it nowhere.
     */
    onclosed?: (hadFocus: boolean) => void;
    /** Milliseconds between two looks at the project's revision. */
    interval?: number;
  }

  let { tabs, onclosed, interval = 2000 }: Props = $props();

  /** True after a reload caused by a change on disk. */
  let reloaded = $state(false);
  /** Tabs closed because their file is gone. */
  let closed: string[] = $state([]);
  /** Grows with every update of the note, to restart its timer. */
  let stamp = $state(0);
  /** Polls in a row that got no answer from the server. */
  let silent = 0;
  /** Whether the server has been out of reach for several polls. */
  let lost = $state(false);

  /** What changed; it goes away on its own. */
  const changes = $derived(
    [
      reloaded ? "Files changed on disk: reloaded." : "",
      closed.length > 0
        ? `Closed, no longer on disk: ${closed.join(", ")}.`
        : "",
    ]
      .filter((part) => part !== "")
      .join(" "),
  );
  // Lost contact stays until a poll gets an answer.
  const message = $derived(
    [changes, lost ? "Lost contact with the studio server" : ""]
      .filter((part) => part !== "")
      .join(" "),
  );

  /** Hides the note about changes; the one about lost contact stays. */
  function dismiss(): void {
    reloaded = false;
    closed = [];
  }

  // The note about changes goes away on its own.
  $effect(() => {
    void stamp;
    if (changes === "") return;
    const timer = setTimeout(dismiss, 8000);
    return () => clearTimeout(timer);
  });

  // A tab whose file is not in the library any more is closed. This also
  // catches a tab restored for a file deleted while the studio was closed.
  // Nothing is closed before the library has been loaded once, nor while it
  // is behind the revision: a definition the studio just created or renamed
  // is not listed yet.
  $effect(() => {
    if (!project.libraryLoaded || project.libraryBehind) return;
    const known = new Set(project.library.map(tabKey));
    const gone = tabs.list
      .filter(isDefinition)
      .filter((tab) => !known.has(tabKey(tab)));
    if (gone.length === 0) return;
    untrack(() => {
      const active = document.activeElement;
      const hadFocus = gone.some(
        (tab) =>
          document
            .getElementById(tabDomId(tab))
            ?.parentElement?.contains(active) ||
          document.getElementById(`${tabDomId(tab)}-panel`)?.contains(active),
      );
      for (const tab of gone) tabs.close(tab);
      closed = [
        ...closed,
        ...gone.map((tab) => `${kindLabel(tab.kind)} ${tab.id}`),
      ];
      stamp += 1;
      onclosed?.(hadFocus);
    });
  });

  /** Polls without an answer before the note says contact was lost. */
  const SILENT_POLLS = 3;

  /**
   * Looks at why a call failed. Returns true when the server says it has no
   * project open (it restarted): the page then goes back to the picker. A
   * call that got no answer counts towards the note about lost contact; any
   * other failure is for the next poll to retry.
   */
  function failed(error: unknown): boolean {
    if (!(error instanceof ApiError)) return false;
    if (error.status === 409) {
      project.serverForgotProject();
      return true;
    }
    silent = error.status === 0 ? silent + 1 : 0;
    lost = silent >= SILENT_POLLS;
    return false;
  }

  async function check(): Promise<void> {
    const known = project.summary;
    if (!known) return;
    let answer;
    try {
      answer = await unwrap(api.GET("/api/project/revision"));
    } catch (error) {
      // The server is busy or gone: the next look tries again.
      failed(error);
      return;
    }
    silent = 0;
    lost = false;
    // The revision restarts at 1 for every project, so only the pair tells
    // that nothing changed. What the studio saved itself is already in
    // `project.summary`, so it does not count as a change.
    const current = project.summary;
    if (
      current?.path !== known.path ||
      (answer.path === current.path && answer.revision === current.revision)
    ) {
      return;
    }
    let fresh;
    try {
      fresh = await unwrap(api.GET("/api/project"));
    } catch (error) {
      failed(error);
      return;
    }
    if (project.summary?.path !== known.path) return;
    if (fresh.path !== known.path) {
      // The server has another project open now: start over with it.
      project.enter(fresh);
      return;
    }
    const loaded = await project.sync(fresh.revision);
    if (project.summary?.path !== known.path) return;
    if (loaded) {
      reloaded = true;
      stamp += 1;
    }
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

<!--
  Always in the page, so that a screen reader announces what it gets. It sits
  in the flow, under the top bar: floating over a corner, it covered the
  controls of whatever lay there.
-->
<div class="watch" role="status">
  {#if message !== ""}
    <Notice tone={lost ? "danger" : "info"} inline announce={false}>
      <p>{message}</p>
      {#if changes !== ""}
        <IconButton icon={X} label="Dismiss" onclick={dismiss} />
      {/if}
    </Notice>
  {/if}
</div>

<style>
  .watch:not(:empty) {
    padding: var(--space-1) var(--space-3);
    border-bottom: var(--rule-width) solid var(--rule);
  }
  .watch :global(.notice) {
    justify-content: space-between;
    flex-wrap: nowrap;
    padding-block: var(--space-1);
  }
</style>
