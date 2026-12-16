<script lang="ts">
  import { tick } from "svelte";
  import { findFieldLine, parseUnplayableReason } from "../library";
  import { kindLabel } from "../kinds";
  import {
    displayName,
    project,
    type LibraryEntry,
  } from "../state/project.svelte";
  import { tabKey, type TabRef } from "../state/tabs.svelte";
  import Badge from "../ui/Badge.svelte";
  import Notice from "../ui/Notice.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import { ContentLoader } from "./content.svelte";

  /** A request to show a field: scroll to its line and highlight it. */
  export interface Reveal {
    /** `tabKey` of the definition. */
    key: string;
    /** Path of the field, as the problems give it. */
    field: string;
  }

  interface Props {
    tab: TabRef;
    /** The library entry of the definition; undefined when it is gone. */
    entry: LibraryEntry | undefined;
    /** Revision of the project; the view loads again when it changes. */
    revision: number;
    reveal: Reveal | null;
    /** The request in `reveal` was handled. */
    onrevealed: () => void;
    /** Opens another definition, from the file an unplayable scenario names. */
    onopen?: (ref: TabRef) => void;
  }

  let { tab, entry, revision, reveal, onrevealed, onopen }: Props = $props();

  // Why a scenario cannot be played; the file it names is a link to it.
  const unplayable = $derived(
    entry?.playable === false
      ? parseUnplayableReason(
          entry.unplayable_reason ?? "it has problems",
          project.library,
        )
      : null,
  );

  const loader = new ContentLoader();
  $effect(() => {
    void revision;
    void loader.load({ kind: tab.kind, id: tab.id });
  });

  const view = $derived(loader.view);
  const lines = $derived(view ? view.text.split("\n") : []);
  // Lines of the fields that have problems, with what is wrong on each.
  const flagged = $derived.by(() => {
    const found: Record<number, string[]> = {};
    for (const problem of view?.problems ?? []) {
      const line = findFieldLine(view!.text, problem.field);
      if (line !== null) {
        found[line] = [...(found[line] ?? []), problem.message];
      }
    }
    return found;
  });

  let region: HTMLElement | undefined = $state();
  let current: number | null = $state(null);

  async function show(line: number | null) {
    current = line;
    if (line === null) return;
    await tick();
    region
      ?.querySelector(`[data-line="${line}"]`)
      ?.scrollIntoView?.({ block: "center" });
  }

  $effect(() => {
    if (!view || !reveal || reveal.key !== tabKey(tab)) return;
    const line = findFieldLine(view.text, reveal.field);
    onrevealed();
    void show(line);
  });
</script>

<article class="definition">
  <header>
    <h2>{entry ? displayName(entry) : tab.id}</h2>
    <p class="meta">
      <span>{kindLabel(tab.kind)}</span>
      <code>{tab.id}</code>
      {#if entry}<code>{entry.path}</code>{/if}
    </p>
    {#if unplayable}
      <p class="unplayable">
        <strong>Unplayable:</strong>
        {#if unplayable.ref && unplayable.path !== entry?.path}
          {@const ref = unplayable.ref}
          <button type="button" class="link path" onclick={() => onopen?.(ref)}>
            {unplayable.path}
          </button>:
        {:else if unplayable.path}
          <code>{unplayable.path}</code>:
        {/if}
        {unplayable.rest}
      </p>
    {/if}
  </header>

  {#if loader.error}
    <ErrorNotice error={loader.error} onretry={() => void loader.load(tab)} />
  {:else if view === null}
    <p class="quiet">Loading...</p>
  {:else}
    {#if view.problems.length > 0}
      <section class="problems" aria-label="Problems of this file">
        <h3>
          {view.problems.length}
          {view.problems.length === 1 ? "problem" : "problems"}
        </h3>
        <ul>
          {#each view.problems as problem, i (i)}
            {@const line = findFieldLine(view.text, problem.field)}
            <li>
              {#if problem.field}<code>{problem.field}</code>{/if}
              {problem.message}
              {#if line !== null}
                <button type="button" class="link" onclick={() => show(line)}>
                  Line {line}
                </button>
              {/if}
            </li>
          {/each}
        </ul>
      </section>
    {/if}

    <Notice>Editing comes in the next version.</Notice>

    <!-- A region that scrolls must take focus, so the keyboard can scroll it. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <div
      class="code"
      role="region"
      aria-label="File text"
      tabindex="0"
      bind:this={region}
    >
      {#each lines as text, i (i)}
        {@const messages = flagged[i + 1]}
        <div
          class="line"
          class:flagged={messages !== undefined}
          class:current={current === i + 1}
          data-line={i + 1}
        >
          <span class="no" aria-hidden="true">{i + 1}</span>
          <span class="flag">
            {#if messages}
              <span title={messages.join("\n")}>
                <Badge tone="danger">!</Badge>
              </span>
              <span class="visually-hidden">Problem: {messages.join(" ")}</span>
            {/if}
          </span>
          <code>{text}</code>
        </div>
      {/each}
    </div>
  {/if}
</article>

<style>
  .definition {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  header h2 {
    margin-bottom: var(--space-1);
  }
  .meta {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-3);
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .meta code {
    font-size: var(--text-xs);
  }
  .unplayable {
    margin: var(--space-1) 0 0;
    font-size: var(--text-sm);
    color: var(--danger);
  }
  .unplayable code,
  .link.path {
    font-family: var(--font-mono);
    font-size: var(--text-xs);
  }
  .link.path {
    margin-left: 0;
  }
  h3 {
    margin: 0 0 var(--space-1);
    font-size: var(--text-md);
    color: var(--danger);
  }
  .problems ul {
    margin: 0;
    padding-left: var(--space-4);
    font-size: var(--text-sm);
  }
  .problems li {
    padding: 2px 0;
  }
  .problems code {
    margin-right: var(--space-1);
    font-size: var(--text-xs);
  }
  .link {
    padding: 0;
    margin-left: var(--space-2);
    font: inherit;
    font-size: var(--text-xs);
    color: var(--accent);
    background: none;
    border: 0;
    cursor: pointer;
    text-decoration: underline;
  }
  .quiet {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .code {
    overflow: auto;
    padding: var(--space-2) 0;
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    background: var(--surface);
    border: var(--rule-width) solid var(--rule);
    border-radius: var(--radius-md);
  }
  .line {
    display: grid;
    grid-template-columns: 3.5em 1.75em max-content;
    border-left: 2px solid transparent;
  }
  .line code {
    font-size: inherit;
    white-space: pre;
  }
  .no {
    padding-right: var(--space-2);
    text-align: right;
    color: var(--ink-muted);
    user-select: none;
  }
  .flag {
    user-select: none;
  }
  .flagged {
    border-left-color: var(--danger);
  }
  .current {
    background: var(--sunken);
  }
</style>
