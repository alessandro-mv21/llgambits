<script lang="ts">
  import { kindLabel } from "../kinds";
  import { displayName, type LibraryEntry } from "../state/project.svelte";
  import { tabKey, type TabRef } from "../state/tabs.svelte";
  import ProblemMark from "./ProblemMark.svelte";

  interface Props {
    /** Heading of the list. */
    title: string;
    /** The definitions to list. */
    refs: readonly TabRef[];
    /** What to say when there are none. */
    none: string;
    /** The library by `tabKey`, to name the definitions and to count their problems. */
    entries: Map<string, LibraryEntry>;
    /** Opens a definition in a tab. */
    onopen: (ref: TabRef) => void;
  }

  let { title, refs, none, entries, onopen }: Props = $props();
</script>

<section aria-label={title}>
  <h3>{title}</h3>
  {#if refs.length === 0}
    <p class="none">{none}</p>
  {:else}
    <ul>
      {#each refs as ref (tabKey(ref))}
        {@const entry = entries.get(tabKey(ref))}
        <li>
          {#if entry}
            <button type="button" class="link" onclick={() => onopen(ref)}>
              <span class="kind">{kindLabel(ref.kind)}</span>
              {displayName(entry)}
              {#if entry.name !== null}<code>{ref.id}</code>{/if}
            </button>
            {#if entry.problems > 0}<ProblemMark count={entry.problems} />{/if}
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

<style>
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
