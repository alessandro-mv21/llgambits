<script lang="ts">
  import ArrowUp from "@lucide/svelte/icons/arrow-up";
  import Board, {
    type BoardToken,
    type Highlight,
  } from "../board/Board.svelte";
  import { inside, type Cell } from "../board/geometry";
  import type { Facing } from "../content/types";
  import type { Doc, EditorState } from "../editor/editor.svelte";
  import Token from "../presentation/Token.svelte";
  import { presentation } from "../presentation/presentation.svelte";
  import { displayName, project } from "../state/project.svelte";
  import Button from "../ui/Button.svelte";
  import Notice from "../ui/Notice.svelte";
  import BoardTools, { type Tool } from "./BoardTools.svelte";
  import {
    hasObstacle,
    moveUnit,
    nextFacing,
    paintElevation,
    placeZone,
    readBoard,
    resizeBoard,
    setTeam,
    toggleObstacle,
    turnUnit,
    zoneAt,
    type Dropped,
  } from "./edit";
  import { useScene, type SceneUnit } from "./scene.svelte";

  interface Props {
    /** The editor of a scenario that has a board. */
    editor: EditorState;
  }

  let { editor }: Props = $props();

  const scene = useScene(() => editor);

  const FACING_KEYS: Record<string, Facing> = {
    ArrowUp: "up",
    ArrowDown: "down",
    ArrowLeft: "left",
    ArrowRight: "right",
  };
  /** How far the handle's arrow, which points up, is turned for each way. */
  const TURN: Record<Facing, number> = {
    up: 0,
    right: 90,
    down: 180,
    left: 270,
  };

  let tool: Tool = $state("select");
  let elevation = $state(1);
  let chosenZone = $state("");
  let turns: number | null = $state(null);
  let cursor: Cell | null = $state(null);
  /**
   * The unit picked up, waiting for the cell it goes to, as its entry and its
   * id: when another unit takes the entry's place (a reorder, a removal) the
   * pick-up is void.
   */
  let pickedUp: { path: string; id: string } | null = $state(null);
  /** The data a resize made, and what it dropped; the note lasts until the data changes. */
  let resized = $state.raw<{ data: unknown; note: string } | null>(null);

  /** The board as it can be drawn; null when its size is not valid. */
  const board = $derived(readBoard(editor.data));
  const zones = $derived(
    project.library
      .filter((entry) => entry.kind === "zones")
      .map((entry) => ({ id: entry.id, name: displayName(entry) })),
  );
  /** The zone the Zone tool places: the chosen one, the first while none is. */
  const zone = $derived(
    zones.some(({ id }) => id === chosenZone)
      ? chosenZone
      : (zones[0]?.id ?? ""),
  );
  const zoneLooks = $derived(
    Object.fromEntries(
      [...new Set((board?.zones ?? []).map((placed) => placed.zone))].map(
        (id) => [id, presentation.zoneFor(id)],
      ),
    ),
  );

  const field = $derived(scene.units.filter((unit) => unit.group === "units"));
  const onBoard = $derived(
    board
      ? field.filter(
          (unit) =>
            unit.position && inside(unit.position, board.width, board.height),
        )
      : [],
  );
  /** The units of the field that have no cell on the board: unplaced, or outside it. */
  const tray = $derived(field.filter((unit) => !onBoard.includes(unit)));
  const selected = $derived(
    scene.units.find((unit) => unit.path === editor.selected),
  );
  const carried = $derived(
    scene.units.find(
      (unit) => unit.path === pickedUp?.path && unit.id === pickedUp.id,
    ),
  );

  const tokens: BoardToken[] = $derived(
    onBoard.flatMap((unit) =>
      unit.position
        ? [
            {
              key: unit.path,
              cell: unit.position,
              look: unit.look,
              team: unit.team,
              facing: unit.facing,
              label: unit.label,
            },
          ]
        : [],
    ),
  );
  /** The cell of the selected unit, when it is on the board. */
  const selectedCell = $derived(
    board &&
      selected?.position &&
      inside(selected.position, board.width, board.height)
      ? selected.position
      : null,
  );
  const highlights: Highlight[] = $derived(
    selectedCell ? [{ cells: [selectedCell], kind: "selection" }] : [],
  );
  const handle = $derived(
    selected && selectedCell && tool === "select"
      ? {
          cell: selectedCell,
          facing: selected.facing,
          label: "Turn a quarter clockwise",
        }
      : null,
  );
  const note = $derived(
    resized && resized.data === editor.data ? resized.note : "",
  );

  // ---- Strokes -----------------------------------------------------------

  /** The undo group of the stroke in progress; none between strokes. */
  let group: string | undefined;
  /** Whether the stroke puts the obstacle or the zone on, or takes it off. */
  let adding = true;
  /** Whether a stroke is being made with the keyboard: Space or Enter held. */
  let keyHeld = false;

  function begin(cell: Cell) {
    group = editor.gesture();
    // The first cell decides, so that dragging over a mix never flickers.
    if (editor.data === null) return;
    if (tool === "obstacle") adding = !hasObstacle(editor.data, cell);
    else if (tool === "zone") adding = zoneAt(editor.data, cell) !== zone;
    paint(cell);
  }

  function paint(cell: Cell) {
    const data = editor.data;
    if (data === null) return;
    let next = data;
    if (tool === "elevation") {
      next = paintElevation(data, [cell], elevation);
    } else if (tool === "obstacle") {
      if (hasObstacle(data, cell) !== adding) next = toggleObstacle(data, cell);
    } else if (tool === "zone" && zone !== "") {
      if ((zoneAt(data, cell) === zone) !== adding) {
        next = placeZone(data, cell, zone, turns);
      }
    }
    editor.edit(next, group);
  }

  function end() {
    group = undefined;
    keyHeld = false;
  }

  /** Makes an edit that is a step of its own, however soon after another. */
  function commit(next: Doc) {
    editor.edit(next, editor.gesture());
  }

  // Leaving mid-stroke (the board is switched off, the tab closes) ends it.
  $effect(() => end);

  // ---- Units -------------------------------------------------------------

  /** Selects a unit, and with it its entry, so that Properties shows its form. */
  function select(unit: SceneUnit) {
    editor.select(unit.path);
  }

  function place(path: string, cell: Cell) {
    const unit = scene.units.find((other) => other.path === path);
    if (unit && editor.data !== null) {
      commit(moveUnit(editor.data, unit.group, unit.index, cell));
    }
  }

  /** Picks a unit up to put it on a cell, or puts it down again. */
  function pick(unit: SceneUnit) {
    select(unit);
    pickedUp = carried === unit ? null : { path: unit.path, id: unit.id };
  }

  function oncell(cell: Cell, event: PointerEvent | KeyboardEvent) {
    cursor = cell;
    const keyboard = event instanceof KeyboardEvent;
    if (tool !== "select") {
      if (!keyboard) return;
      if (keyHeld) {
        paint(cell);
      } else {
        keyHeld = true;
        begin(cell);
      }
      return;
    }
    if (keyboard && event.repeat) return;
    const there = onBoard.find(
      (unit) => unit.position?.[0] === cell[0] && unit.position[1] === cell[1],
    );
    if (carried) {
      // The unit goes where it is put, on another unit too: the engine says so.
      if (there !== carried) place(carried.path, cell);
      pickedUp = null;
    } else if (there) {
      // A key picks a unit up to carry it; a click only selects it.
      select(there);
      pickedUp = keyboard ? { path: there.path, id: there.id } : null;
    }
  }

  function oncursor(cell: Cell) {
    cursor = cell;
    if (keyHeld) paint(cell);
  }

  function turn(unit: SceneUnit, facing: Facing | null) {
    if (editor.data !== null) {
      commit(turnUnit(editor.data, unit.group, unit.index, facing));
    }
  }

  function switchTeam(unit: SceneUnit) {
    if (editor.data !== null) {
      const team = unit.team === "player" ? "opponent" : "player";
      commit(setTeam(editor.data, unit.group, unit.index, team));
    }
  }

  // ---- Size --------------------------------------------------------------

  function droppedText(
    { obstacles, zones }: Dropped,
    width: number,
    height: number,
  ) {
    const parts = [
      obstacles > 0
        ? `${obstacles} ${obstacles === 1 ? "obstacle" : "obstacles"}`
        : "",
      zones > 0 ? `${zones} ${zones === 1 ? "zone" : "zones"}` : "",
    ].filter(Boolean);
    return parts.length === 0
      ? ""
      : `Dropped ${parts.join(" and ")} outside ${width}×${height}`;
  }

  function resize(width: number, height: number) {
    if (editor.data === null) return;
    const result = resizeBoard(editor.data, width, height);
    commit(result.data);
    resized = {
      data: result.data,
      note: droppedText(result.dropped, width, height),
    };
  }

  // ---- Keys --------------------------------------------------------------

  /** Whether a key press is typing in a field, which keeps its keys. */
  const typing = (event: KeyboardEvent) =>
    event.target instanceof HTMLInputElement ||
    event.target instanceof HTMLSelectElement ||
    event.target instanceof HTMLTextAreaElement;

  /**
   * What the board does not take: Shift and an arrow turn the selected unit,
   * T switches its team, 0 to 9 choose the elevation to paint, Escape puts
   * down what is picked up, or goes back to the Select tool.
   */
  function onkeydown(event: KeyboardEvent) {
    if (typing(event)) return;
    if (event.key === "Escape") {
      if (pickedUp !== null) pickedUp = null;
      else tool = "select";
      return;
    }
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.shiftKey && Object.hasOwn(FACING_KEYS, event.key)) {
      if (!selected) return;
      event.preventDefault();
      turn(selected, FACING_KEYS[event.key]);
    } else if (event.shiftKey) {
      return;
    } else if (event.key.toLowerCase() === "t") {
      if (selected && !event.repeat) switchTeam(selected);
    } else if (/^[0-9]$/.test(event.key)) {
      elevation = Number(event.key);
      tool = "elevation";
    }
  }

  function onkeyup(event: KeyboardEvent) {
    if (event.key === "Enter" || event.key === " ") end();
  }

  /** A key stroke is over when focus leaves: its `keyup` may never come. */
  function onfocusout() {
    if (keyHeld) end();
  }
</script>

<!-- The keys of the board's tools work anywhere in the board's area. -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="area" {onkeydown} {onkeyup} {onfocusout}>
  {#if board}
    <BoardTools
      bind:tool
      bind:elevation
      bind:zone={() => zone, (id) => (chosenZone = id)}
      bind:turns
      {zones}
      width={board.width}
      height={board.height}
      {note}
      onresize={resize}
    />

    <div class="stage">
      <Board
        {board}
        {tokens}
        teamColours={scene.teamColours}
        {zoneLooks}
        {highlights}
        {cursor}
        paint={tool !== "select"}
        {oncell}
        {oncursor}
        {handle}
        onhandle={() => selected && turn(selected, nextFacing(selected.facing))}
        ondragstart={(key) => {
          pickedUp = null;
          const unit = scene.units.find((other) => other.path === key);
          if (unit) select(unit);
        }}
        ondrop={place}
        onstrokestart={begin}
        onstroke={paint}
        onstrokeend={end}
      />
    </div>

    {#if selected}
      <div class="unit" role="group" aria-label="Selected unit">
        <span aria-hidden="true">
          <Token
            look={selected.look}
            team={selected.team}
            teamColours={scene.teamColours}
            facing={selected.facing}
            size={32}
            label={selected.label}
          />
        </span>
        <strong>{selected.name}</strong>
        <button
          type="button"
          class="handle"
          aria-label="Facing {selected.facing ??
            'auto'}, turn a quarter clockwise"
          title="Shift and an arrow key set the facing"
          onclick={() => turn(selected, nextFacing(selected.facing))}
        >
          <span style:transform="rotate({TURN[selected.facing ?? 'up']}deg)">
            <ArrowUp size={16} aria-hidden="true" />
          </span>
          Facing {selected.facing ?? "auto"}
        </button>
        {#if selected.facing !== null}
          <Button variant="quiet" onclick={() => turn(selected, null)}>
            Face the nearest enemy
          </Button>
        {/if}
        <Button onclick={() => switchTeam(selected)} title="Key T">
          Team: {selected.team}
        </Button>
      </div>
    {/if}

    <section class="tray" aria-label="Not on the board">
      <h3>Not on the board</h3>
      {#if tray.length === 0}
        <p class="none">Every unit is on the board.</p>
      {:else}
        <ul>
          {#each tray as unit (unit.path)}
            <li>
              <button
                type="button"
                class="piece"
                aria-pressed={carried === unit}
                onclick={() => pick(unit)}
              >
                <span aria-hidden="true">
                  <Token
                    look={unit.look}
                    team={unit.team}
                    teamColours={scene.teamColours}
                    facing={unit.facing}
                    size={28}
                    label={unit.label}
                  />
                </span>
                {unit.name}
                {#if unit.position}<span class="outside">
                    outside the board
                  </span>{/if}
              </button>
            </li>
          {/each}
        </ul>
      {/if}
      {#if scene.units.some((unit) => unit.group === "reserve")}
        <p class="none">
          The units of the reserve have no cell: they are in the Reserve list
          below.
        </p>
      {/if}
      {#if carried}
        <p class="none" role="status">
          Placing {carried.name}: choose a cell and press Enter, or Escape to
          give up.
        </p>
      {/if}
    </section>
  {:else}
    <Notice tone="danger">
      <p>
        The width or the height of the board is not a whole number of at least
        1, so it cannot be drawn. Fix it in the JSON of the definition, or
        switch the board off.
      </p>
    </Notice>
  {/if}
</div>

<style>
  .area {
    display: flex;
    flex-direction: column;
    gap: var(--space-3);
  }
  .stage {
    /* The board sizes itself from this box, so it needs a height of its own. */
    height: clamp(16rem, 45vh, 28rem);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
    overflow: hidden;
  }
  .unit {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: var(--space-2);
  }
  .handle,
  .piece {
    display: inline-flex;
    align-items: center;
    gap: var(--space-2);
    min-height: 32px;
    padding: var(--space-1) var(--space-3);
    font: inherit;
    font-size: var(--text-sm);
    color: var(--ink);
    background: var(--surface);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-md);
    cursor: pointer;
  }
  .handle:hover,
  .piece:hover {
    border-color: var(--ink-muted);
  }
  .handle span {
    display: inline-flex;
  }
  .piece[aria-pressed="true"] {
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  .tray h3 {
    margin: 0 0 var(--space-1);
    font-size: var(--text-md);
  }
  .tray ul {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-2);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
  .outside {
    font-size: var(--text-xs);
    color: var(--danger);
  }
</style>
