<script lang="ts">
  import Form from "../forms/Form.svelte";
  import JsonView from "../forms/JsonView.svelte";
  import { get, parsePath } from "../forms/paths";
  import ToggleButton from "../forms/widgets/ToggleButton.svelte";
  import UnitSources from "../scenario/UnitSources.svelte";
  import type { SceneUnit } from "../scenario/scene.svelte";
  import { humanize } from "../forms/schema";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import { isDoc, type EditorState } from "./editor.svelte";
  import { focusField } from "./focus";
  import { entryOfField, hiddenInHeader } from "./layouts";

  interface Props {
    editor: EditorState;
    /** Opens the look of a unit for editing; see `UnitSources`. */
    oneditlook?: (unit: SceneUnit) => void;
  }

  let { editor, oneditlook }: Props = $props();

  let formRoot: HTMLElement | undefined = $state();

  // What is selected: the definition itself, or one of the entries of a list.
  const entry = $derived(
    editor.selected === ""
      ? null
      : entryOfField(editor.ref.kind, editor.selected),
  );
  const value = $derived(
    editor.data === null
      ? undefined
      : entry === null
        ? editor.data
        : get(editor.data, parsePath(editor.selected)),
  );
  const title = $derived(
    entry === null
      ? "Definition"
      : `${humanize(editor.lists.find((l) => l.field === entry.list)?.singular ?? entry.list)} ${entry.index + 1}`,
  );

  // A problem that was clicked asks for its field to be focused, once the
  // form it is in is on the page.
  $effect(() => {
    const request = editor.focusRequest;
    if (
      request === null ||
      editor.showJson ||
      !formRoot?.isConnected ||
      formRoot.dataset.selected !== editor.selected
    ) {
      return;
    }
    focusField(formRoot, request.field);
    editor.focusRequest = null;
  });
</script>

<!-- The history keys work anywhere in the properties, text fields included. -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="properties" onkeydown={(event) => editor.handleKey(event)}>
  {#if editor.phase === "ready" && value !== undefined}
    <div class="head">
      <h3>{title}</h3>
      <ToggleButton
        pressed={editor.showJson}
        onclick={() => (editor.showJson = !editor.showJson)}
      >
        JSON
      </ToggleButton>
    </div>
    {#if entry?.list === "units" || entry?.list === "reserve"}
      <UnitSources {editor} {oneditlook} />
    {/if}
    {#key editor.selected}
      {#if editor.showJson}
        <JsonView
          {value}
          refuse={entry === null
            ? (next) =>
                isDoc(next)
                  ? null
                  : "A definition must be a JSON object, so nothing was changed."
            : undefined}
          onchange={(next) =>
            entry === null
              ? editor.edit(next)
              : editor.editAt(editor.selected, next)}
        />
      {:else}
        <div
          class="form"
          bind:this={formRoot}
          data-selected={editor.selected}
          tabindex="-1"
        >
          {#if entry === null}
            <Form
              schema={editor.schema}
              {value}
              onchange={(next) => editor.edit(next)}
              problems={editor.problemsFor("")}
              choices={editor.choices}
              hidden={hiddenInHeader(editor.ref.kind)}
            />
          {:else}
            <Form
              schema={editor.itemSchema(entry.list)}
              {value}
              onchange={(next) => editor.editAt(editor.selected, next)}
              problems={editor.problemsFor(editor.selected)}
              choices={editor.choices}
            />
          {/if}
        </div>
      {/if}
    {/key}
  {:else if editor.phase === "failed" && editor.loadError}
    <ErrorNotice
      error={editor.loadError}
      onretry={() => void editor.reload()}
    />
  {:else if editor.phase === "unreadable"}
    <p class="quiet">
      The file is not a JSON object: there is nothing to edit here.
    </p>
  {:else}
    <p class="quiet">Loading…</p>
  {/if}
</div>

<style>
  .properties {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-2);
  }
  h3 {
    margin: 0;
    font-size: var(--text-md);
  }
  .form:focus {
    outline: none;
  }
  .quiet {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
