<script lang="ts">
  import Board, {
    type BoardFloat,
    type BoardToken,
    type Highlight,
  } from "../board/Board.svelte";
  import type { Cell } from "../board/geometry";
  import type { BoardDef, Team } from "../content/types";
  import { presentation } from "../presentation/presentation.svelte";
  import type { Float } from "./animation";
  import type { StateView } from "./battle.svelte";
  import type { DrawnUnit } from "./draw";

  interface Props {
    /** The grid of the battle: its size, obstacles and elevation. */
    board: BoardDef;
    /** The zones that are on the board now, which are not the ones it started with. */
    zones: StateView["zones"];
    units: DrawnUnit[];
    teamColours: Record<Team, string>;
    /** Marks over the cells: what can be reached or aimed at, and what is selected. */
    highlights?: Highlight[];
    /** Where the units that are moving are drawn, instead of where they are. */
    moved?: Map<string, Cell>;
    /** The units that flash, by id, with the milliseconds it lasts. */
    flashes?: Map<string, number>;
    /** Numbers rising over units. */
    floats?: Float[];
    /** The cell the keyboard is on. */
    cursor?: Cell | null;
    /** A click, or Enter on the cursor cell. */
    oncell?: (cell: Cell) => void;
    /** The pointer is over a cell, or off the board. */
    onhover?: (cell: Cell | null) => void;
    /** An arrow key moves the cursor. */
    oncursor?: (cell: Cell) => void;
  }

  let {
    board,
    zones,
    units,
    teamColours,
    highlights = [],
    moved = new Map(),
    flashes = new Map(),
    floats = [],
    cursor = null,
    oncell,
    onhover,
    oncursor,
  }: Props = $props();

  const drawn: BoardDef = $derived({
    ...board,
    zones: zones.map(({ zone, cell, turns }) => ({ zone, cell, turns })),
  });
  const zoneLooks = $derived(
    Object.fromEntries(
      [...new Set(zones.map(({ zone }) => zone))].map((id) => [
        id,
        presentation.zoneFor(id),
      ]),
    ),
  );
  const cellOf = (unit: DrawnUnit["unit"]): Cell | null =>
    moved.get(unit.id) ?? (unit.position as Cell | null);
  /** Every unit that has a cell: the KO ones stay where they fell. */
  const tokens: BoardToken[] = $derived(
    units.flatMap((drawn) => {
      const cell = cellOf(drawn.unit);
      if (cell === null) return [];
      const { unit, look, label, hp, resources, badges, ko, charging, active } =
        drawn;
      return [
        {
          key: unit.id,
          cell,
          look,
          team: unit.team,
          facing: unit.facing,
          label,
          hp,
          resources,
          badges,
          ko,
          charging,
          active,
          flash: flashes.get(unit.id),
        },
      ];
    }),
  );
  const rising: BoardFloat[] = $derived(
    floats.flatMap((float) => {
      const unit = units.find(({ unit }) => unit.id === float.unit)?.unit;
      const cell = unit ? cellOf(unit) : null;
      return cell ? [{ ...float, cell }] : [];
    }),
  );
</script>

<Board
  board={drawn}
  {tokens}
  {teamColours}
  {zoneLooks}
  {highlights}
  floats={rising}
  {cursor}
  oncell={(cell) => oncell?.(cell)}
  {onhover}
  oncursor={(cell) => oncursor?.(cell)}
/>
