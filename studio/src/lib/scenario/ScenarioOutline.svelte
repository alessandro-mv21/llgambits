<script lang="ts">
  import { isDoc, type EditorState, type Phase } from "../editor/editor.svelte";
  import UsesList from "../library/UsesList.svelte";
  import type { LibraryEntry } from "../state/project.svelte";
  import type { TabRef } from "../state/tabs.svelte";
  import { useScene } from "./scene.svelte";

  interface Props {
    /** The editor of a scenario. */
    editor: EditorState;
    /** The library by `tabKey`, to name the content the scenario uses. */
    entries: Map<string, LibraryEntry>;
    /** Opens a definition in a tab. */
    onopen: (ref: TabRef) => void;
  }

  let { editor, entries, onopen }: Props = $props();

  const scene = useScene(() => editor);

  /** What to say instead of the outline while the scenario is not ready. */
  const NOT_READY: Record<Exclude<Phase, "ready">, string> = {
    loading: "Loading the scenario…",
    failed: "The scenario could not be loaded.",
    unreadable: "The file is not a JSON object, so it has no outline.",
  };

  const text = (value: unknown) => (typeof value === "string" ? value : "");

  /** The sections that select an entry of the scenario, each with its lines. */
  const parts = $derived.by(() => {
    const unitLines = (group: "units" | "reserve") =>
      scene.units
        .filter((unit) => unit.group === group)
        .map((unit) => ({
          path: unit.path,
          label: unit.name,
          note: unit.team,
        }));
    return [
      { title: "Units", none: "No units.", lines: unitLines("units") },
      { title: "Reserve", none: "No reserve.", lines: unitLines("reserve") },
      {
        title: "Objectives",
        none: "No objectives.",
        lines: editor.entries("objectives").map((objective, i) => {
          const fields = isDoc(objective) ? objective : {};
          return {
            path: `objectives[${i}]`,
            label: text(fields.text) || text(fields.id) || `Objective ${i + 1}`,
            note: text(fields.result),
          };
        }),
      },
      {
        title: "Direction",
        none: "No reactions.",
        lines: editor.entries("direction").map((_, i) => ({
          path: `direction[${i}]`,
          label: editor.sentences[`direction[${i}]`] ?? "Incomplete reaction",
          note: "",
        })),
      },
    ];
  });
</script>

<nav class="outline" aria-label="Scenario outline">
  {#if editor.phase !== "ready"}
    <p class="quiet">{NOT_READY[editor.phase]}</p>
  {:else}
    {#each parts as part (part.title)}
      <section aria-label={part.title}>
        <h3>{part.title}</h3>
        {#if part.lines.length === 0}
          <p class="quiet">{part.none}</p>
        {:else}
          <ul>
            {#each part.lines as item (item.path)}
              <li>
                <button
                  type="button"
                  class="line"
                  aria-pressed={editor.selected === item.path}
                  onclick={() => editor.select(item.path)}
                >
                  <span>{item.label}</span>
                  {#if item.note}<span class="note">{item.note}</span>{/if}
                </button>
              </li>
            {/each}
          </ul>
        {/if}
      </section>
    {/each}
    <UsesList
      title="Content it uses"
      refs={editor.uses}
      none="It uses nothing."
      {entries}
      {onopen}
    />
  {/if}
</nav>

<style>
  .outline {
    padding: var(--space-2);
    border-top: var(--rule-width) solid var(--rule);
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
  .line {
    display: flex;
    gap: var(--space-2);
    align-items: baseline;
    width: 100%;
    padding: var(--space-1) var(--space-2);
    font: inherit;
    font-size: var(--text-sm);
    text-align: left;
    color: var(--ink);
    background: none;
    border: 0;
    border-left: 2px solid transparent;
    border-radius: var(--radius-sm);
    cursor: pointer;
  }
  .line:hover {
    background: var(--surface);
  }
  .line[aria-pressed="true"] {
    border-left-color: var(--accent);
    background: var(--surface);
  }
  .note {
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  .quiet {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
