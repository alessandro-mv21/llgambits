<script lang="ts">
  import Board, { type BoardToken } from "../board/Board.svelte";
  import type { Cell } from "../board/geometry";
  import type { BoardDef, Team } from "../content/types";
  import { presentation } from "../presentation/presentation.svelte";
  import type { StateView } from "./battle.svelte";
  import type { DrawnUnit } from "./draw";

  interface Props {
    /** The grid of the battle: its size, obstacles and elevation. */
    board: BoardDef;
    /** The zones that are on the board now, which are not the ones it started with. */
    zones: StateView["zones"];
    units: DrawnUnit[];
    teamColours: Record<Team, string>;
  }

  let { board, zones, units, teamColours }: Props = $props();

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
  /** Every unit that has a cell: the KO ones stay where they fell. */
  const tokens: BoardToken[] = $derived(
    units.flatMap(({ unit, look, label, hp, badges, ko, charging, active }) =>
      unit.position
        ? [
            {
              key: unit.id,
              cell: unit.position as Cell,
              look,
              team: unit.team,
              facing: unit.facing,
              label,
              hp,
              badges,
              ko,
              charging,
              active,
            },
          ]
        : [],
    ),
  );
</script>

<Board board={drawn} {tokens} {teamColours} {zoneLooks} />
