<script lang="ts">
  import { humanize } from "../forms/schema";
  import { isDoc, type EditorState } from "../editor/editor.svelte";
  import { ContentLoader } from "../library/content.svelte";
  import Token from "../presentation/Token.svelte";
  import { displayName, project } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";
  import { modelGives, useModelsValue } from "./overrides";
  import { useScene, type SceneUnit, type UnitView } from "./scene.svelte";

  interface Props {
    /** The editor of the scenario; the unit shown is its selected entry. */
    editor: EditorState;
    /** Opens the look of a unit for editing. The Edit look link shows only when this is given. */
    oneditlook?: (unit: SceneUnit) => void;
  }

  let { editor, oneditlook }: Props = $props();

  const scene = useScene(() => editor);
  const unit = $derived(scene.units.find((u) => u.path === editor.selected));
  const view = $derived(unit?.view ?? null);

  // The unit model, as its file writes it, tells which of the values the
  // scenario replaces the model gives too.
  const model = new ContentLoader();
  const modelId = $derived(unit?.model ?? null);
  $effect(() => {
    void project.summary?.revision;
    void model.load(modelId === null ? null : { kind: "units", id: modelId });
  });
  const modelData = $derived(isDoc(model.view?.data) ? model.view.data : null);

  const SOURCES: Record<UnitView["sources"][string], string> = {
    scenario: "set here",
    model: "from the model",
    every_unit: "every unit has it",
    default: "default",
  };

  const nameOf = (
    kind: "elements" | "resources" | "skills" | "passives",
    id: string,
  ) => {
    const found = project.library.find((e) => e.kind === kind && e.id === id);
    return found ? displayName(found) : id;
  };

  /** What a path of the server's `values` is called. */
  function labelOf(path: string): string {
    const [head, second, third] = path.split(".");
    if (head === "stats" && second === "resistances") {
      return `${nameOf("elements", third)} resistance`;
    }
    if (head === "stats") return humanize(second);
    if (head === "resources") {
      return `${nameOf("resources", second)}: ${third.replace("_", " ")}`;
    }
    return path === "hp" ? "Starting HP" : humanize(path);
  }

  /** A value as people read it. */
  function show(path: string, value: UnitView["values"][string]): string {
    if (Array.isArray(value)) {
      const kind = path === "skills" ? "skills" : "passives";
      return value.length === 0
        ? "none"
        : value.map((id) => nameOf(kind, id)).join(", ");
    }
    if (typeof value === "boolean") return value ? "yes" : "no";
    if (value === null) return path === "facing" ? "nearest enemy" : "none";
    return String(value);
  }

  const rows = $derived(
    Object.entries(view?.values ?? {}).map(([path, value]) => {
      const source = view?.sources[path] ?? "default";
      return {
        path,
        label: labelOf(path),
        value: show(path, value),
        source: SOURCES[source],
        // Only a value the scenario replaces and the model gives goes back.
        goesBack: source === "scenario" && modelGives(modelData, path),
      };
    }),
  );

  function goBack(path: string) {
    if (unit === undefined || editor.data === null) return;
    editor.edit(useModelsValue(editor.data, unit.path, path), editor.gesture());
  }
</script>

{#if unit}
  <section class="sources" aria-label="Unit values">
    <div class="who">
      <Token
        look={unit.look}
        team={unit.team}
        teamColours={scene.teamColours}
        size={40}
        label={unit.label}
      />
      <div class="text">
        <strong>{unit.name}</strong>
        {#if unit.model}<span class="quiet">{unit.model}</span>{/if}
      </div>
      {#if oneditlook}
        <Button variant="quiet" onclick={() => oneditlook(unit)}>
          Edit look
        </Button>
      {/if}
    </div>
    {#if view && view.problems.length > 0}
      <Notice tone="danger">
        <ul>
          {#each view.problems as problem, i (i)}<li>{problem}</li>{/each}
        </ul>
      </Notice>
    {/if}
    {#if rows.length > 0}
      <table>
        <thead class="visually-hidden">
          <tr>
            <th scope="col">Field</th>
            <th scope="col">Value</th>
            <th scope="col">Source</th>
          </tr>
        </thead>
        <tbody>
          {#each rows as row (row.path)}
            <tr>
              <th scope="row">{row.label}</th>
              <td>{row.value}</td>
              <td>
                <div class="source">
                  <span class="quiet">{row.source}</span>
                  {#if row.goesBack}
                    <Button
                      variant="quiet"
                      aria-label="Use the model's {row.label}"
                      onclick={() => goBack(row.path)}
                    >
                      Use the model's
                    </Button>
                  {/if}
                </div>
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    {:else if view === null}
      <p class="quiet">
        Values appear once the server has read the unit as it is now.
      </p>
    {/if}
  </section>
{/if}

<style>
  .sources {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    padding-bottom: var(--space-3);
    border-bottom: var(--rule-width) solid var(--rule);
  }
  .who {
    display: flex;
    align-items: center;
    gap: var(--space-2);
  }
  .text {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-width: 0;
  }
  .quiet {
    margin: 0;
    font-size: var(--text-xs);
    color: var(--ink-muted);
  }
  ul {
    margin: 0;
    padding-left: var(--space-4);
  }
  table {
    width: 100%;
    font-size: var(--text-sm);
    border-collapse: collapse;
  }
  th[scope="row"] {
    font-weight: 400;
    text-align: left;
  }
  /* The source and its button stack, so that the narrow panel keeps "from the model" on one line. */
  .source {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    white-space: nowrap;
  }
  th,
  td {
    padding: var(--space-1) var(--space-2) var(--space-1) 0;
    vertical-align: baseline;
  }
</style>
