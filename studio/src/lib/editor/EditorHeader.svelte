<script lang="ts">
  import { kindLabel } from "../kinds";
  import { parseUnplayableReason } from "../library";
  import LookPreview from "../presentation/LookPreview.svelte";
  import { presentation } from "../presentation/presentation.svelte";
  import { resolveLook, sectionOf, unitModels } from "../presentation/rows";
  import { displayName, project } from "../state/project.svelte";
  import { tabKey, type TabRef } from "../state/tabs.svelte";
  import Button from "../ui/Button.svelte";
  import type { EditorState } from "./editor.svelte";
  import SaveStatus from "./SaveStatus.svelte";

  interface Props {
    editor: EditorState;
    /** Opens another definition, from the links of "used by" and of the reason a scenario is unplayable. */
    onopen: (ref: TabRef) => void;
    /** Starts renaming this definition; the Rename button shows only when it is given. */
    onrename?: () => void;
    /** Opens the look of this definition for editing; its preview and Edit look show only when it is given. */
    oneditlook?: () => void;
  }

  let { editor, onopen, onrename, oneditlook }: Props = $props();

  const entry = $derived(
    project.library.find((item) => tabKey(item) === editor.key),
  );
  const data = $derived(editor.data ?? {});
  const name = $derived(
    typeof data.name === "string" && data.name !== ""
      ? data.name
      : editor.ref.id,
  );
  const description = $derived(
    typeof data.description === "string" ? data.description : "",
  );
  // How the board draws it, for the kinds that have a look.
  const look = $derived.by(() => {
    const section = sectionOf(editor.ref.kind);
    return section === null
      ? null
      : resolveLook(
          presentation.file,
          { section, id: editor.ref.id },
          { name, model: null },
          unitModels(project.library),
          presentation.images,
        );
  });
  const nameOf = (ref: TabRef) => {
    const found = project.library.find((item) => tabKey(item) === tabKey(ref));
    return found ? displayName(found) : ref.id;
  };

  // Why a scenario cannot be played; the file it names is a link to it.
  const unplayable = $derived(
    entry?.playable === false
      ? parseUnplayableReason(
          entry.unplayable_reason ?? "it has problems",
          project.library,
        )
      : null,
  );
</script>

<header class="head">
  <div class="top">
    <h2>
      <button
        type="button"
        class="name"
        aria-current={editor.selected === "" ? "true" : undefined}
        onclick={() => editor.select("")}
      >
        {name}
      </button>
    </h2>
    <SaveStatus {editor} />
  </div>
  <p class="meta">
    <span>{kindLabel(editor.ref.kind)}</span>
    <code>{editor.ref.id}</code>
    {#if editor.path}<code>{editor.path}</code>{/if}
    {#if onrename}
      <Button variant="quiet" onclick={onrename}>Rename</Button>
    {/if}
  </p>
  {#if look && oneditlook}
    <p class="look">
      <LookPreview resolved={look} label={name} />
      <Button variant="quiet" onclick={oneditlook}>Edit look</Button>
    </p>
  {/if}
  {#if description}<p class="description">{description}</p>{/if}
  <p class="summary" class:quiet={editor.summary === null}>
    {editor.summary ?? "No summary yet: the definition is incomplete."}
  </p>
  {#if unplayable}
    <p class="unplayable">
      <strong>Unplayable:</strong>
      {#if unplayable.ref && unplayable.path !== entry?.path}
        {@const ref = unplayable.ref}
        <button type="button" class="link path" onclick={() => onopen(ref)}>
          {unplayable.path}
        </button>:
      {:else if unplayable.path}
        <code>{unplayable.path}</code>:
      {/if}
      {unplayable.rest}
    </p>
  {/if}
  <p class="used">
    <span class="label">Used by</span>
    {#if editor.usedBy.length === 0}
      <span class="quiet">nothing</span>
    {:else}
      {#each editor.usedBy as ref (tabKey(ref))}
        <button type="button" class="link" onclick={() => onopen(ref)}>
          {nameOf(ref)}
          <span class="kind">{kindLabel(ref.kind)}</span>
        </button>
      {/each}
    {/if}
  </p>
</header>

<style>
  .head {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .top {
    display: flex;
    align-items: baseline;
    gap: var(--space-3);
  }
  h2 {
    flex: 1;
    margin: 0;
  }
  .name {
    padding: 0;
    font: inherit;
    color: inherit;
    text-align: left;
    background: none;
    border: 0;
    border-bottom: 2px solid transparent;
    cursor: pointer;
  }
  .name[aria-current="true"] {
    border-bottom-color: var(--accent);
  }
  p {
    margin: 0;
  }
  .meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-3);
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .meta code {
    font-size: var(--text-xs);
  }
  .look {
    display: flex;
    align-items: center;
    gap: var(--space-3);
  }
  .description {
    font-size: var(--text-sm);
  }
  .summary {
    font-family: var(--font-serif);
  }
  .quiet,
  .kind {
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  .summary.quiet {
    font-size: var(--text-sm);
    font-style: italic;
  }
  .unplayable {
    font-size: var(--text-sm);
    color: var(--danger);
  }
  .unplayable code,
  .link.path {
    font-family: var(--font-mono);
    font-size: var(--text-xs);
  }
  .used {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-2) var(--space-3);
    font-size: var(--text-sm);
  }
  .label {
    font-size: var(--text-xs);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  .link {
    padding: 0;
    font: inherit;
    color: var(--accent);
    background: none;
    border: 0;
    cursor: pointer;
    text-decoration: underline;
  }
</style>
