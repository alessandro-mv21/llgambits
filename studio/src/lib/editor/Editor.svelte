<script lang="ts">
  import { kindLabel } from "../kinds";
  import { describe, humanize, link } from "../forms/schema";
  import BoardSwitch from "../scenario/BoardSwitch.svelte";
  import ScenarioBoard from "../scenario/ScenarioBoard.svelte";
  import UnitCards from "../scenario/UnitCards.svelte";
  import { displayName, project } from "../state/project.svelte";
  import type { TabRef } from "../state/tabs.svelte";
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import { isDoc, type EditorState } from "./editor.svelte";
  import EditorHeader from "./EditorHeader.svelte";
  import EntryList from "./EntryList.svelte";
  import { LAYOUTS } from "./layouts";

  interface Props {
    editor: EditorState;
    /** Opens another definition. */
    onopen: (ref: TabRef) => void;
    /** Starts renaming this definition; the Rename button shows only when it is given. */
    onrename?: () => void;
  }

  let { editor, onopen, onrename }: Props = $props();

  const layout = $derived(LAYOUTS[editor.ref.kind]);

  // What a chip names: the kind of content its field refers to, if it does.
  const properties = $derived.by(() => {
    const root = describe(link(editor.schema));
    return root.kind === "object" ? root.properties : {};
  });

  function chipsOf(field: string): string[] {
    const value = editor.data?.[field];
    const shape = properties[field] ? describe(properties[field]) : null;
    const refersTo =
      shape?.kind === "reference-list" || shape?.kind === "map"
        ? shape.refersTo
        : undefined;
    const nameOf = (id: string) =>
      refersTo === undefined
        ? id
        : displayName(
            project.library.find(
              (entry) => entry.kind === refersTo && entry.id === id,
            ) ?? { id, name: null },
          );
    if (Array.isArray(value)) return value.map((id) => nameOf(String(id)));
    if (typeof value === "object" && value !== null) {
      return Object.entries(value).map(([key, item]) =>
        typeof item === "number" ? `${key}: ${item}` : nameOf(key),
      );
    }
    return [];
  }
</script>

<!-- The history keys work anywhere in the editor, text fields included. -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="editor" onkeydown={(event) => editor.handleKey(event)}>
  {#if editor.phase === "loading"}
    <p class="quiet">Loading…</p>
  {:else if editor.phase === "failed" && editor.loadError}
    <ErrorNotice
      error={editor.loadError}
      onretry={() => void editor.reload()}
    />
  {:else if editor.phase === "unreadable"}
    <h2>{editor.ref.id}</h2>
    <p class="quiet">{kindLabel(editor.ref.kind)} <code>{editor.path}</code></p>
    <Notice tone="danger">
      <p>
        This file is not a JSON object, so the studio cannot edit it. Fix it in
        a text editor: the studio loads it again when it changes.
      </p>
      {#if editor.problems.length > 0}
        <ul>
          {#each editor.problems as problem, i (i)}
            <li>{problem.message}</li>
          {/each}
        </ul>
      {/if}
    </Notice>
    <!-- A region that scrolls must take focus, so the keyboard can scroll it. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <pre
      class="text"
      role="region"
      aria-label="File text"
      tabindex="0">{editor.text}</pre>
  {:else}
    {#if editor.saveState === "conflict"}
      <Notice tone="danger">
        <p>
          {editor.path} changed on disk while you were editing it. Load the file to
          see what is on disk; your edits stay in the undo history. Or keep your version,
          which overwrites the file.
        </p>
        {#if editor.conflictError}<p>{editor.conflictError.message}</p>{/if}
        <p class="buttons">
          <Button onclick={() => void editor.loadFile()}>Load the file</Button>
          <Button onclick={() => void editor.keepMine()}>
            Keep my version
          </Button>
        </p>
      </Notice>
    {/if}
    {#if editor.note}
      <Notice>{editor.note}</Notice>
    {/if}
    <EditorHeader {editor} {onopen} {onrename} />
    {#if layout.battlefield}
      <section class="battlefield" aria-label="Battlefield">
        <BoardSwitch {editor} />
        {#if isDoc(editor.data?.board)}
          <ScenarioBoard {editor} />
        {:else}
          <UnitCards {editor} />
        {/if}
      </section>
    {/if}
    {#each layout.lists as entries (entries.field)}
      <EntryList
        title={humanize(entries.field)}
        singular={entries.singular}
        list={entries.field}
        count={editor.entries(entries.field).length}
        sentences={editor.sentences}
        problemsOf={(path) => editor.problemsOfEntry(path)}
        selected={editor.selected}
        variants={editor.variantsOf(entries.field)}
        onselect={(path) => editor.select(path)}
        onadd={(variant) => editor.addEntry(entries.field, variant)}
        onduplicate={(index) => editor.duplicateEntry(entries.field, index)}
        ondelete={(index) => editor.deleteEntry(entries.field, index)}
        onmove={(from, to) => editor.moveEntry(entries.field, from, to)}
      />
    {/each}
    {#each layout.chips as field (field)}
      {@const chips = chipsOf(field)}
      <section class="chips" aria-label={humanize(field)}>
        <h3>{humanize(field)}</h3>
        {#if chips.length === 0}
          <p class="quiet">None. Add them in the definition's properties.</p>
        {:else}
          <ul>
            {#each chips as chip, i (i)}<li>{chip}</li>{/each}
          </ul>
        {/if}
      </section>
    {/each}
  {/if}
</div>

<style>
  .editor {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }
  h2 {
    margin: 0;
  }
  .battlefield {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  p {
    margin: 0;
  }
  .quiet {
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  code {
    font-size: var(--text-xs);
  }
  .buttons {
    display: flex;
    gap: var(--space-2);
    margin-top: var(--space-2);
  }
  ul {
    margin: var(--space-1) 0 0;
    padding-left: var(--space-4);
  }
  .text {
    margin: 0;
    padding: var(--space-2) var(--space-3);
    overflow: auto;
    font-family: var(--font-mono);
    font-size: var(--text-sm);
    background: var(--surface);
    border: var(--rule-width) solid var(--rule);
    border-radius: var(--radius-md);
  }
  .chips h3 {
    margin: 0 0 var(--space-1);
    font-size: var(--text-md);
  }
  .chips ul {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .chips li {
    padding: 0 var(--space-2);
    font-size: var(--text-sm);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-sm);
  }
</style>
