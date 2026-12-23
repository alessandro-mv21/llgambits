<script lang="ts">
  import { onDestroy, untrack } from "svelte";
  import type { Highlight } from "../board/Board.svelte";
  import type { Cell } from "../board/geometry";
  import type { Team } from "../content/types";
  import { presentation } from "../presentation/presentation.svelte";
  import { unitModels } from "../presentation/rows";
  import { displayName, project } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import LoadFailed from "../ui/LoadFailed.svelte";
  import Notice from "../ui/Notice.svelte";
  import BottomPanel from "../workspace/BottomPanel.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import SaveReplayDialog from "../replays/SaveReplayDialog.svelte";
  import type { ChangesSource } from "../replays/replays";
  import { Animator } from "./animator.svelte";
  import {
    battle,
    canAdvance,
    DIALOGUE_MS,
    type BattleCommand,
  } from "./battle.svelte";
  import BattleBoard from "./BattleBoard.svelte";
  import BattleLog from "./BattleLog.svelte";
  import BattleSummary from "./BattleSummary.svelte";
  import CommandBar from "./CommandBar.svelte";
  import DetailsPanel from "./DetailsPanel.svelte";
  import DialoguePanel from "./DialoguePanel.svelte";
  import { drawUnits } from "./draw";
  import { dialogueOf } from "./log";
  import PlayControls from "./PlayControls.svelte";
  import PlaySetup from "./PlaySetup.svelte";
  import PreviewPanel from "./PreviewPanel.svelte";
  import SessionLost from "./SessionLost.svelte";
  import {
    aimedUnits,
    planOf,
    unitAt,
    type Choice,
    type Plan,
    type Selection,
  } from "./targeting";
  import StaleNotice from "./StaleNotice.svelte";
  import TimeBar from "./TimeBar.svelte";
  import TurnStrip from "./TurnStrip.svelte";
  import UnitList from "./UnitList.svelte";

  interface Props {
    /** The user asks to replay a battle, or a saved replay, on the current content. */
    onchanges: (source: ChangesSource) => void;
    /** The user goes back to the Design mode. */
    ondesign: () => void;
  }

  let { onchanges, ondesign }: Props = $props();

  // The battle outlives this screen, which the Design mode takes the place of:
  // the workspace ends it with the project. Nothing plays while out of sight.
  onDestroy(() => battle.pause());
  // What was edited meanwhile may have made the battle stale.
  $effect(() => {
    void project.summary?.revision;
    untrack(() => void battle.followProject());
  });

  let bottomTab = $state("log");
  /** Whether the dialog that saves the battle as a replay is open. */
  let saving = $state(false);
  /** The name of the replay last saved, shown until dismissed. */
  let saved: string | null = $state(null);
  /** Counts the replays saved, so that the list of them loads again. */
  let savedCount = $state(0);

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

  // The command just carried out is shown happening, over the state it left:
  // only the step of one command forward is, not a jump through the history.
  // Any key or click ends it at once.
  const animator = new Animator();
  onDestroy(() => animator.skip());
  const battleId = $derived(view?.id ?? null);
  const cursorAt = $derived(view?.cursor ?? null);
  let shownAt: { id: string | null; cursor: number | null } = {
    id: null,
    cursor: null,
  };
  $effect(() => {
    const now = { id: battleId, cursor: cursorAt };
    untrack(() => {
      const before = shownAt;
      shownAt = now;
      animator.skip();
      if (
        view &&
        now.id === before.id &&
        before.cursor !== null &&
        now.cursor === before.cursor + 1
      ) {
        animator.play(view.log.at(-1)?.events ?? [], battle.speed);
      }
    });
  });

  const dialogue = $derived(view ? dialogueOf(view.log) : []);
  /** The point of the battle whose dialogue the user has read. */
  let read: string | null = $state(null);
  const dialogueKey = $derived(view ? `${view.id}:${view.cursor}` : null);
  /** How long a line stays when the battle plays itself; null: until it is read. */
  const dialogueDelay = $derived.by(() => {
    const speed = battle.speed;
    return battle.running && speed !== "off" ? DIALOGUE_MS[speed] : null;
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

  /** Leaves a battle the server lost, so that Play starts from its setup. */
  function backToDesign() {
    battle.forget();
    ondesign();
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

<svelte:window
  onkeydown={() => animator.skip()}
  onpointerdown={() => animator.skip()}
/>

<div class="play">
  <div class="main">
    <div class="scroll">
      {#if battle.error}
        <ErrorNotice
          error={battle.error}
          ondismiss={() => battle.dismissError()}
        />
      {/if}
      {#if saved !== null}
        <Notice tone="positive" inline>
          <p>Saved replay {saved}</p>
          <Button onclick={() => (saved = null)}>Dismiss</Button>
        </Notice>
      {/if}
      {#if view?.stale}
        <StaleNotice
          onrestart={() => void battle.restart()}
          onchanges={() => onchanges({ battle: view.id })}
        />
      {/if}
      {#if view && battle.lost}
        <SessionLost
          what="battle"
          ondesign={backToDesign}
          onagain={() => void battle.restart()}
        />
      {:else if view}
        <header>
          <p>
            <strong>{scenarioName}</strong>
            · Seed {view.seed} · Player: {view.controllers.player} · Opponent: {view
              .controllers.opponent}{#if view.origin}
              · {view.origin}{/if}
          </p>
          <Button variant="quiet" onclick={() => battle.forget()}>
            New battle
          </Button>
        </header>
        <TurnStrip {view} units={drawn} {teamColours} />
        <div class="stage">
          {#if dialogue.length > 0 && read !== dialogueKey}
            <DialoguePanel
              lines={dialogue}
              delay={dialogueDelay}
              ondismiss={() => (read = dialogueKey)}
            />
          {/if}
          {#if view.state.board}
            <BattleBoard
              board={view.state.board}
              zones={view.state.zones}
              units={drawn}
              {teamColours}
              {highlights}
              moved={animator.moved}
              flashes={animator.flashes}
              floats={animator.floats}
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
              flashes={animator.flashes}
              floats={animator.floats}
            />
          {/if}
        </div>
        <section class="commands" aria-label="Commands">
          {#if view.state.outcome}
            <BattleSummary
              outcome={view.state.outcome}
              objectives={view.state.objectives}
              onrestart={() => void battle.restart()}
              onsave={() => (saving = true)}
              onchanges={() => onchanges({ battle: view.id })}
            />
          {:else if commands && turnUnit}
            <CommandBar
              {commands}
              unit={turnUnit}
              grid={view.state.board !== null}
              {choice}
              onchoose={(next) => (choice = next)}
              oncommand={run}
            />
          {:else}
            <p class="waiting">A controller commands the unit in turn.</p>
          {/if}
        </section>
      {:else}
        <PlaySetup />
      {/if}
    </div>
    {#if view && !battle.lost}
      <section class="transport" aria-label="Playback">
        <PlayControls
          running={battle.running}
          canPlay={canAdvance(view)}
          speed={battle.speed}
          onplay={() => battle.play()}
          onpause={() => battle.pause()}
          onspeed={(speed) => (battle.speed = speed)}
          onrestart={() => void battle.restart()}
          onsave={() => (saving = true)}
        />
        <TimeBar
          cursor={view.cursor}
          total={view.total}
          canStep={canAdvance(view)}
          ongoto={(index) => void battle.goto(index)}
          onstep={() => void battle.step()}
          onrun={() => void battle.run()}
        />
      </section>
    {/if}
  </div>
  {#if view && !battle.lost}
    <aside class="side" aria-label="Preview and details">
      <PreviewPanel
        {view}
        command={plan.command}
        recipients={plan.recipients}
      />
      {#if shown}<DetailsPanel {view} selection={shown} />{/if}
    </aside>
  {/if}
  {#if view}
    <section class="bottom" aria-label="Log, replays and batch">
      <BottomPanel mode="play" bind:selected={bottomTab}>
        {#snippet children(id)}
          {#if id === "log"}
            <BattleLog
              log={view.log}
              cursor={view.cursor}
              units={view.state.units}
              ongoto={(index) => void battle.goto(index)}
              onunit={selectUnit}
            />
          {:else if id === "replays"}
            {#key savedCount}
              {#await import("../replays/ReplaysPanel.svelte") then panel}
                <panel.default {onchanges} />
              {:catch}
                <LoadFailed what="The Replays panel" />
              {/await}
            {/key}
          {:else if id === "batch"}
            {#await import("../batch/BatchPanel.svelte") then panel}
              <panel.default {ondesign} />
            {:catch}
              <LoadFailed what="The Batch panel" />
            {/await}
          {/if}
        {/snippet}
      </BottomPanel>
    </section>
  {/if}
</div>

{#if saving && view}
  <SaveReplayDialog
    battle={view}
    onsaved={(name) => {
      saved = name;
      savedCount++;
    }}
    onclose={() => (saving = false)}
  />
{/if}

<style>
  .play {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 20rem;
    grid-template-rows: minmax(0, 1fr) 14rem;
    height: 100%;
    min-height: 0;
  }
  /* The playback bar keeps its own row under the column that scrolls. */
  .main {
    display: flex;
    flex-direction: column;
    grid-column: 1;
    grid-row: 1;
    min-width: 0;
    min-height: 0;
  }
  .scroll {
    display: flex;
    flex: 1;
    flex-direction: column;
    min-height: 0;
    overflow-y: auto;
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
  /* Notices above it make the column scroll before they squeeze the board. */
  .stage {
    position: relative;
    flex: 1;
    min-height: 10rem;
  }
  .transport {
    display: flex;
    flex: none;
    align-items: flex-end;
    border-top: var(--rule-width) solid var(--rule);
  }
  .transport > :global(:last-child) {
    flex: 1;
    min-width: 0;
    align-self: center;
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
    min-height: 0;
    border-top: var(--rule-width) solid var(--rule);
    overflow: hidden;
  }
</style>
