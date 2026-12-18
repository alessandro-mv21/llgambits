<script lang="ts">
  import { onDestroy } from "svelte";
  import type { Team } from "../content/types";
  import { presentation } from "../presentation/presentation.svelte";
  import { unitModels } from "../presentation/rows";
  import { displayName, project } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";
  import { battle } from "./battle.svelte";
  import BattleBoard from "./BattleBoard.svelte";
  import { drawUnits } from "./draw";
  import PlaySetup from "./PlaySetup.svelte";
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
          />
        {:else}
          <UnitList units={drawn} {teamColours} />
        {/if}
      </div>
      <section class="commands" aria-label="Commands"></section>
    {:else}
      <PlaySetup />
    {/if}
  </div>
  {#if view}
    <aside class="side" aria-label="Preview and details"></aside>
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
