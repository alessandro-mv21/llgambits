<script lang="ts">
  import { onDestroy, untrack } from "svelte";
  import type { Highlight } from "../board/Board.svelte";
  import type { Cell } from "../board/geometry";
  import type { Team } from "../content/types";
  import { presentation } from "../presentation/presentation.svelte";
  import { unitModels } from "../presentation/rows";
  import { displayName, project } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";
  import { battle, type BattleCommand } from "./battle.svelte";
  import BattleBoard from "./BattleBoard.svelte";
  import CommandBar from "./CommandBar.svelte";
  import DetailsPanel from "./DetailsPanel.svelte";
  import { drawUnits } from "./draw";
  import PlaySetup from "./PlaySetup.svelte";
  import PreviewPanel from "./PreviewPanel.svelte";
  import {
    aimedUnits,
    planOf,
    unitAt,
    type Choice,
    type Plan,
    type Selection,
  } from "./targeting";
  import TurnStrip from "./TurnStrip.svelte";
  import UnitList from "./UnitList.svelte";

  // Leaving Play, closing the project and opening another all end here: the
  // workspace goes with each of them.
  onDestroy(() => battle.forget());

  const view = $derived(battle.view);
  const models = $derived(unitModels(project.library));
  const drawn = $derived(
    view
      ? drawUnits(view, {
          token: (unit) =>
            presentation.tokenFor(
              view.scenario,
              { id: unit.id, model: unit.model, name: unit.name },
              models,
            ),
          badge: (status) =>
            presentation.badgeFor("statuses", status.status, status.name),
        })
      : [],
  );
  const scenarioName = $derived.by(() => {
    const entry = project.library.find(
      (e) => e.kind === "scenarios" && e.id === view?.scenario,
    );
    return entry ? displayName(entry) : (view?.scenario ?? "");
  });

  /** What the user has chosen to do with the unit in turn. */
  let choice: Choice | null = $state(null);
  /** The cell the pointer is over, and the one the keyboard is on. */
  let pointerCell: Cell | null = $state(null);
  let cursor: Cell | null = $state(null);
  /** The unit of the list the pointer is over, on a battle without a grid. */
  let hoverUnit: string | null = $state(null);
  let selection: Selection | null = $state(null);

  // The commands the bar offers are the manual unit's, when it is its turn.
  const commands = $derived(view?.due === "manual" ? view.commands : null);
  const turnUnit = $derived(view?.state.turn?.unit ?? null);
  const nothing: Plan = {
    highlights: [],
    command: null,
    hovered: false,
    recipients: [],
  };
  const planFor = (hover: {
    cell?: Cell | null;
    unit?: string | null;
  }): Plan =>
    commands && turnUnit ? planOf(commands, choice, turnUnit, hover) : nothing;
  const plan = $derived(
    planFor({ cell: pointerCell ?? cursor, unit: hoverUnit }),
  );
  const aims = $derived(commands ? aimedUnits(commands, choice) : []);
  const shown = $derived<Selection | null>(
    selection ?? (turnUnit ? { kind: "unit", unit: turnUnit } : null),
  );
  /** The cell of the selection, marked on the board. */
  const selectedCell = $derived.by((): Cell | null => {
    const current = shown;
    if (current === null || !view) return null;
    if (current.kind === "cell") return current.cell;
    const position = view.state.units.find(
      (unit) => unit.id === current.unit,
    )?.position;
    return position ? (position as Cell) : null;
  });
  const highlights: Highlight[] = $derived([
    ...(selectedCell
      ? [{ cells: [selectedCell], kind: "selection" as const }]
      : []),
    ...plan.highlights,
  ]);

  // Whatever was chosen belongs to the point of the battle it was chosen at.
  $effect(() => {
    void [view?.id, view?.cursor, view?.total];
    untrack(() => (choice = null));
  });

  function run(command: BattleCommand) {
    choice = null;
    void battle.command(command);
  }

  function selectUnit(id: string) {
    selection = { kind: "unit", unit: id };
  }

  /** A click on a cell carries out the hovered command if it is one, else selects. */
  function pickCell(cell: Cell) {
    const { command, hovered } = planFor({ cell });
    if (command && hovered) return run(command);
    const unit = view ? unitAt(view.state.units, cell) : undefined;
    selection = unit ? { kind: "unit", unit: unit.id } : { kind: "cell", cell };
  }

  function pickUnit(id: string) {
    const { command, hovered } = planFor({ unit: id });
    if (command && hovered) return run(command);
    selectUnit(id);
  }

  // A project is open whenever this screen is; the ink stands in while it closes.
  const teamColours: Record<Team, string> = $derived(
    project.summary?.team_colours ?? {
      player: "var(--ink)",
      opponent: "var(--ink)",
    },
  );
</script>

<div class="play">
  <div class="main">
    {#if battle.error}
      <Notice tone="danger">
        <p>{battle.error.message}</p>
        <Button onclick={() => battle.dismissError()}>Dismiss</Button>
      </Notice>
    {/if}
    {#if view}
      <header>
        <p>
          <strong>{scenarioName}</strong>
          · Seed {view.seed} · Player: {view.controllers.player} · Opponent: {view
            .controllers.opponent}
        </p>
        <Button variant="quiet" onclick={() => battle.forget()}>
          New battle
        </Button>
      </header>
      <TurnStrip {view} units={drawn} {teamColours} />
      <div class="stage">
        {#if view.state.board}
          <BattleBoard
            board={view.state.board}
            zones={view.state.zones}
            units={drawn}
            {teamColours}
            {highlights}
            {cursor}
            oncell={pickCell}
            onhover={(cell) => (pointerCell = cell)}
            oncursor={(cell) => {
              pointerCell = null;
              cursor = cell;
            }}
          />
        {:else}
          <UnitList
            units={drawn}
            {teamColours}
            {aims}
            selected={shown?.kind === "unit" ? shown.unit : null}
            onpick={pickUnit}
            onhover={(unit) => (hoverUnit = unit)}
          />
        {/if}
      </div>
      <section class="commands" aria-label="Commands">
        {#if commands && turnUnit}
          <CommandBar
            {commands}
            unit={turnUnit}
            grid={view.state.board !== null}
            {choice}
            onchoose={(next) => (choice = next)}
            oncommand={run}
          />
        {:else}
          <p class="waiting">
            {view.due === "over"
              ? "The battle is over."
              : "A controller commands the unit in turn."}
          </p>
        {/if}
      </section>
    {:else}
      <PlaySetup />
    {/if}
  </div>
  {#if view}
    <aside class="side" aria-label="Preview and details">
      <PreviewPanel
        {view}
        command={plan.command}
        recipients={plan.recipients}
      />
      {#if shown}<DetailsPanel {view} selection={shown} />{/if}
    </aside>
    <section class="bottom" aria-label="Log"></section>
  {/if}
</div>

<style>
  .play {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 20rem;
    grid-template-rows: minmax(0, 1fr) 12rem;
    height: 100%;
    min-height: 0;
  }
  .main {
    display: flex;
    flex-direction: column;
    grid-column: 1;
    grid-row: 1;
    min-width: 0;
    min-height: 0;
    overflow: auto;
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: var(--space-3);
    padding: var(--space-1) var(--space-3);
    font-size: var(--text-sm);
    border-bottom: var(--rule-width) solid var(--rule);
  }
  header p {
    margin: 0;
  }
  .stage {
    flex: 1;
    min-height: 0;
  }
  .commands {
    min-height: 3rem;
    border-top: var(--rule-width) solid var(--rule);
  }
  .waiting {
    margin: 0;
    padding: var(--space-2) var(--space-3);
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .side {
    grid-column: 2;
    grid-row: 1;
    border-left: var(--rule-width) solid var(--rule);
    overflow: auto;
  }
  .bottom {
    grid-column: 1 / -1;
    grid-row: 2;
    border-top: var(--rule-width) solid var(--rule);
    overflow: auto;
  }
</style>
