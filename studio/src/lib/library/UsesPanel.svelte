<script lang="ts">
  import { kindLabel } from "../kinds";
  import { displayName, type LibraryEntry } from "../state/project.svelte";
  import { tabKey, type TabRef } from "../state/tabs.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import { ContentLoader } from "./content.svelte";
  import UsesList from "./UsesList.svelte";

  interface Props {
    /** The selected definition; null when none is. */
    selected: TabRef | null;
    /** The library by `tabKey`, to name the definitions. */
    entries: Map<string, LibraryEntry>;
    /** Revision of the project; the panel loads again when it changes. */
    revision: number;
    /** Opens a definition in a tab. */
    onopen: (ref: TabRef) => void;
  }

  let { selected, entries, revision, onopen }: Props = $props();

  const loader = new ContentLoader();
  $effect(() => {
    void revision;
    void loader.load(
      selected ? { kind: selected.kind, id: selected.id } : null,
    );
  });

  const entryOf = (ref: TabRef) => entries.get(tabKey(ref));
</script>

{#if selected === null}
  <p class="none">Pick a definition in the library to see what it uses.</p>
{:else}
  <p class="who">
    <strong>
      {entryOf(selected) ? displayName(entryOf(selected)!) : selected.id}
    </strong>
    <span class="kind">{kindLabel(selected.kind)}</span>
    <code>{selected.id}</code>
  </p>
  {#if loader.error}
    <ErrorNotice
      error={loader.error}
      onretry={() => void loader.load(selected)}
    />
  {:else if loader.view === null}
    <p class="none">Loading...</p>
  {:else}
    <UsesList
      title="Uses"
      refs={loader.view.uses}
      none="It uses nothing."
      {entries}
      {onopen}
    />
    <UsesList
      title="Used by"
      refs={loader.view.used_by}
      none="Nothing uses it."
      {entries}
      {onopen}
    />
  {/if}
{/if}

<style>
  .who {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-2);
  }
  .kind,
  code {
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
