<script lang="ts">
  import { kindLabel } from "../kinds";
  import { displayName, type LibraryEntry } from "../state/project.svelte";
  import { tabKey, type TabRef } from "../state/tabs.svelte";
  import Panel from "../ui/Panel.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import { ContentLoader } from "./content.svelte";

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

{#snippet links(title: string, refs: TabRef[], none: string)}
  <section>
    <h3>{title}</h3>
    {#if refs.length === 0}
      <p class="none">{none}</p>
    {:else}
      <ul>
        {#each refs as ref (tabKey(ref))}
          {@const entry = entryOf(ref)}
          <li>
            {#if entry}
              <button type="button" class="link" onclick={() => onopen(ref)}>
                <span class="kind">{kindLabel(ref.kind)}</span>
                {displayName(entry)}
                {#if entry.name !== null}<code>{ref.id}</code>{/if}
              </button>
            {:else}
              <span class="kind">{kindLabel(ref.kind)}</span>
              <code>{ref.id}</code>
              <span class="none">not in the project</span>
            {/if}
          </li>
        {/each}
      </ul>
    {/if}
  </section>
{/snippet}

<aside aria-label="Properties">
  <Panel label="Properties">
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
        {@render links("Uses", loader.view.uses, "It uses nothing.")}
        {@render links("Used by", loader.view.used_by, "Nothing uses it.")}
      {/if}
    {/if}
  </Panel>
</aside>

<style>
  aside {
    padding: var(--space-2);
  }
  .who {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-2);
  }
  h3 {
    margin: var(--space-3) 0 var(--space-1);
    font-family: var(--font-sans);
    font-size: var(--text-xs);
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ink-muted);
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    padding: var(--space-1) 0;
    font-size: var(--text-sm);
  }
  .link {
    padding: 0;
    font: inherit;
    text-align: left;
    color: var(--accent);
    background: none;
    border: 0;
    cursor: pointer;
    text-decoration: underline;
  }
  .kind {
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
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
