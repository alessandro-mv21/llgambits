<script lang="ts">
  import { asApiError, type ApiError } from "../api/client";
  import SaveNotices from "../editor/SaveNotices.svelte";
  import SaveStatus from "../editor/SaveStatus.svelte";
  import { kindLabel } from "../kinds";
  import { displayName, project } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import LookControls from "./LookControls.svelte";
  import LookPreview from "./LookPreview.svelte";
  import { presentation } from "./presentation.svelte";
  import type { PresentationEditor } from "./presentationEditor.svelte";
  import {
    lookAt,
    lookKey,
    resolveLook,
    unitModels,
    unusedLooks,
    type Known,
    type LookAddress,
    type LookSection,
  } from "./rows";
  import TeamColours from "./TeamColours.svelte";

  interface Props {
    editor: PresentationEditor;
  }

  let { editor }: Props = $props();

  let root: HTMLElement | undefined = $state();
  let teamError: ApiError | null = $state(null);

  const models = $derived(unitModels(project.library));
  const images = $derived(presentation.images);
  const ofKind = (kind: string) =>
    project.library.filter((entry) => entry.kind === kind);
  const scenarios = $derived(ofKind("scenarios"));

  // The units of every scenario are what the scenario units' rows are made of.
  $effect(() => {
    if (editor.phase !== "ready") return;
    editor.loadScenarioUnits(
      scenarios.map((entry) => entry.id),
      project.summary?.revision,
    );
  });

  // What the file has a look for and the project has no longer. Until the
  // library is known, nothing can be said of it.
  const unused = $derived.by(() => {
    if (!project.libraryLoaded) return [];
    const ids = (kind: string) => new Set(ofKind(kind).map((e) => e.id));
    const known: Known = {
      ids: {
        units: ids("units"),
        statuses: ids("statuses"),
        elements: ids("elements"),
        zones: ids("zones"),
      },
      units: Object.fromEntries(
        Object.entries(editor.scenarioUnits).map(([scenario, units]) => [
          scenario,
          units ? new Set(units.map((unit) => unit.id)) : undefined,
        ]),
      ),
      scenarios: ids("scenarios"),
    };
    return unusedLooks(editor.data, known);
  });

  const SECTIONS: { section: LookSection; title: string; none: string }[] = [
    { section: "units", title: "Unit models", none: "No unit models." },
    { section: "statuses", title: "Statuses", none: "No statuses." },
    { section: "elements", title: "Elements", none: "No elements." },
    { section: "zones", title: "Zones", none: "No zones." },
  ];

  /** The unit model, status, element or zone of a section, as the library has it. */
  const entriesOf = (section: LookSection) =>
    ofKind(section).map((entry) => ({
      address: { section, id: entry.id } as LookAddress,
      name: displayName(entry),
    }));

  async function saveTeams(team_colours: { player: string; opponent: string }) {
    const known = project.summary;
    if (known === null) return;
    teamError = null;
    try {
      await project.saveSettings({
        name: known.name,
        seed: known.seed,
        team_colours,
      });
    } catch (error) {
      teamError = asApiError(error);
    }
  }

  // "Edit look" asks for a row: it is brought forward and its first control
  // takes the focus, once the row is in the page (the units of a scenario
  // arrive after the tab does).
  $effect(() => {
    const request = editor.focusRequest;
    void editor.scenarioUnits;
    void project.library;
    if (request === null || root === undefined) return;
    const row = root.querySelector<HTMLElement>(
      `[data-row="${lookKey(request)}"]`,
    );
    if (row === null) return;
    row.scrollIntoView?.({ block: "start" });
    row
      .querySelector<HTMLElement>(
        ".controls select, .controls input, .controls button",
      )
      ?.focus();
    editor.focusRequest = null;
  });
</script>

<!-- The history keys work anywhere in the tab, text fields included. -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
  class="presentation"
  bind:this={root}
  onkeydown={(event) => editor.handleKey(event)}
>
  {#if editor.phase === "loading"}
    <p class="quiet">Loading…</p>
  {:else if editor.phase === "failed" && editor.loadError}
    <ErrorNotice
      error={editor.loadError}
      onretry={() => void editor.reload()}
    />
  {:else}
    <SaveNotices {editor} path="presentation.json" />
    <header class="head">
      <h2>Presentation</h2>
      <SaveStatus {editor} />
    </header>
    <p class="quiet">
      How things look on the board. A field you leave alone takes the default.
    </p>
    {#if editor.problems.length > 0}
      <Notice tone="danger">
        <p>
          Some of presentation.json could not be read. What could not is not
          shown here, and saving the file leaves it out.
        </p>
        <ul>
          {#each editor.problems as problem, i (i)}
            <li>
              {#if problem.field}<code>{problem.field}</code>:{/if}
              {problem.message}
            </li>
          {/each}
        </ul>
      </Notice>
    {/if}

    <section aria-labelledby="presentation-teams">
      <h3 id="presentation-teams">Teams</h3>
      <p class="quiet">
        Saved with the project settings. Undo does not cover them.
      </p>
      {#if project.summary}
        <TeamColours
          colours={project.summary.team_colours}
          onchange={(colours) => void saveTeams(colours)}
        />
      {/if}
      {#if teamError}<ErrorNotice error={teamError} />{/if}
    </section>

    {#each SECTIONS as { section, title, none } (section)}
      {@const rows = entriesOf(section)}
      <section aria-labelledby="presentation-{section}">
        <h3 id="presentation-{section}">{title}</h3>
        {#if rows.length === 0}
          <p class="quiet">{none}</p>
        {/if}
        {#each rows as { address, name } (address.id)}
          {@render row(address, name, null)}
        {/each}
      </section>
      {#if section === "units"}
        <section aria-labelledby="presentation-scenario-units">
          <h3 id="presentation-scenario-units">Scenario units</h3>
          <p class="quiet">
            A unit's look over its model's. A field left alone takes the
            model's.
          </p>
          {#if scenarios.length === 0}
            <p class="quiet">No scenarios.</p>
          {/if}
          {#each scenarios as scenario (scenario.id)}
            {@const units = editor.scenarioUnits[scenario.id]}
            <div
              class="scenario"
              role="group"
              aria-label={displayName(scenario)}
            >
              <h4>{displayName(scenario)}</h4>
              {#if units === undefined}
                <p class="quiet">Loading its units…</p>
              {:else if units === null}
                <p class="quiet">Its units could not be read.</p>
              {:else if units.length === 0}
                <p class="quiet">No units.</p>
              {:else}
                {#each units as unit (unit.id)}
                  {@render row(
                    {
                      section: "scenario_units",
                      scenario: scenario.id,
                      id: unit.id,
                    },
                    unit.name,
                    unit.model,
                  )}
                {/each}
              {/if}
            </div>
          {/each}
        </section>
      {/if}
    {/each}

    {#if unused.length > 0}
      <section aria-labelledby="presentation-unused">
        <h3 id="presentation-unused">Not used</h3>
        <p class="quiet">
          Looks of contents that are not in the project. They come back if the
          content does.
        </p>
        {#each unused as address (lookKey(address))}
          {@render row(address, address.id, null, true)}
        {/each}
      </section>
    {/if}
  {/if}
</div>

{#snippet row(
  address: LookAddress,
  name: string,
  model: string | null,
  removable: boolean = false,
)}
  {@const resolved = resolveLook(
    editor.file,
    address,
    { name, model },
    models,
    images,
  )}
  <div
    class="row"
    role="group"
    aria-label={removable ? `${name}, not used` : name}
    data-row={lookKey(address)}
  >
    <LookPreview {resolved} label={name} />
    <div class="body">
      <p class="who">
        <strong>{name}</strong>
        {#if name !== address.id}<code>{address.id}</code>{/if}
        {#if address.section === "scenario_units"}
          <span class="quiet">{kindLabel("scenarios")} {address.scenario}</span>
        {/if}
        {#if removable}
          <Button
            variant="quiet"
            aria-label="Remove the look of {address.id}"
            onclick={() => editor.remove(address)}
          >
            Remove
          </Button>
        {/if}
      </p>
      <LookControls
        kind={resolved.kind}
        look={lookAt(editor.data, address)}
        resolved={resolved.look}
        {images}
        onchange={(field, value) => editor.setField(address, field, value)}
      />
    </div>
  </div>
{/snippet}

<style>
  .presentation {
    display: flex;
    flex-direction: column;
    gap: var(--space-4);
  }
  .head {
    display: flex;
    align-items: baseline;
    gap: var(--space-3);
  }
  h2,
  h3,
  h4,
  p {
    margin: 0;
  }
  h3 {
    font-size: var(--text-md);
  }
  h4 {
    font-size: var(--text-sm);
  }
  section {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .scenario {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .row {
    display: flex;
    gap: var(--space-3);
    padding: var(--space-2) 0;
    border-top: var(--rule-width) solid var(--rule);
  }
  .body {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: var(--space-2);
    min-width: 0;
  }
  .who {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-2);
  }
  .quiet {
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  code {
    font-size: var(--text-xs);
  }
  ul {
    margin: var(--space-1) 0 0;
    padding-left: var(--space-4);
  }
</style>
