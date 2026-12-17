import { api, unwrap } from "../api/client";
import type { Cell } from "../board/geometry";
import type { Facing, Team } from "../content/types";
import { isDoc, type Doc, type EditorState } from "../editor/editor.svelte";
import { presentation } from "../presentation/presentation.svelte";
import type { ResolvedToken } from "../presentation/look";
import { displayName, project } from "../state/project.svelte";
import type { UnitList } from "./edit";

/** What the studio takes from the server's view of a unit: how the unit reads, not what it is. */
interface UnitName {
  id: string;
  name: string;
  model: string | null;
}

/** The units of a scenario as the server merged them. */
interface UnitNames {
  units: UnitName[];
  reserve: UnitName[];
}

/** A unit of the scenario as the board and the cards draw it. */
export interface SceneUnit {
  /** Its entry in the scenario: `units[0]`. It names the unit on the board. */
  path: string;
  group: UnitList;
  index: number;
  id: string;
  /** The name people read: the scenario's, else the model's, else the id. */
  name: string;
  /** Id of its unit model; null for a unit written in full. */
  model: string | null;
  team: Team;
  /** Where the scenario puts it; null for a unit with no position. */
  position: Cell | null;
  /** The way it is turned; null to face the nearest enemy. */
  facing: Facing | null;
  look: ResolvedToken;
  /** What a screen reader says of it: "Iron Knight, player". */
  label: string;
}

const FACINGS: readonly string[] = ["up", "down", "left", "right"];

const isCell = (value: unknown): value is Cell =>
  Array.isArray(value) &&
  value.length === 2 &&
  value.every((part) => Number.isInteger(part));

/**
 * The units of a scenario with their names and looks.
 *
 * Where a unit is, which way it faces and which team it is on are read from
 * the document being edited, so that an edit shows at once. The name and the
 * model come from the server's merged view of the units when it is about the
 * same unit (an entry added since may not be in it yet), and from the entry
 * otherwise.
 *
 * Args:
 *   data: The scenario as it is being edited.
 *   views: What the server last said of its units; null before it has.
 *   lookOf: The look of a unit by its id, its model and its name.
 */
export function sceneUnits(
  data: Doc | null,
  views: UnitNames | null,
  lookOf: (unit: {
    id: string;
    model: string | null;
    name: string;
  }) => ResolvedToken,
): SceneUnit[] {
  const text = (value: unknown) => (typeof value === "string" ? value : "");
  return (["units", "reserve"] as const).flatMap((group) => {
    const entries = Array.isArray(data?.[group]) ? data[group] : [];
    return entries.flatMap((entry: unknown, index: number) => {
      if (!isDoc(entry)) return [];
      const id = text(entry.id);
      const view = views?.[group][index];
      const known = view?.id === id ? view : undefined;
      const name =
        known?.name ?? (text(entry.name) || id || `Unit ${index + 1}`);
      const model = known ? known.model : text(entry.unit) || null;
      const team: Team = entry.team === "opponent" ? "opponent" : "player";
      return [
        {
          path: `${group}[${index}]`,
          group,
          index,
          id,
          name,
          model,
          team,
          position: isCell(entry.position) ? entry.position : null,
          facing: FACINGS.includes(String(entry.facing))
            ? (entry.facing as Facing)
            : null,
          look: lookOf({ id, model, name }),
          label: `${name}, ${team}`,
        },
      ];
    });
  });
}

/**
 * The units of the scenario an editor holds, ready to draw. Call it while a
 * component is initialised: it asks the server for the units when the
 * component starts and again every time the project's revision changes (a
 * save, or a change of a model on disk), and drops answers that a later
 * request overtook. While there is no answer, or after a failed one, the
 * entries speak for themselves. It also gives the colour of each team's ring.
 *
 * Args:
 *   editor: Gives the editor of a scenario.
 */
export function useScene(editor: () => EditorState): {
  readonly units: SceneUnit[];
  readonly teamColours: Record<Team, string>;
} {
  let views = $state.raw<UnitNames | null>(null);
  let call = 0;

  $effect(() => {
    void project.summary?.revision;
    const mine = ++call;
    unwrap(
      api.GET("/api/content/scenarios/{scenario_id}/units", {
        params: { path: { scenario_id: editor().ref.id } },
      }),
    ).then(
      (answer) => {
        if (mine === call) views = answer;
      },
      // The entries still say who the units are.
      () => undefined,
    );
  });

  const models = $derived(
    project.library
      .filter((entry) => entry.kind === "units")
      .map((entry) => ({ id: entry.id, name: displayName(entry) })),
  );
  const units = $derived(
    sceneUnits(editor().data, views, (unit) =>
      presentation.tokenFor(editor().ref.id, unit, models),
    ),
  );
  return {
    get units() {
      return units;
    },
    get teamColours() {
      // A project is open whenever an editor is; the ink stands in while it closes.
      return (
        project.summary?.team_colours ?? {
          player: "var(--ink)",
          opponent: "var(--ink)",
        }
      );
    },
  };
}
