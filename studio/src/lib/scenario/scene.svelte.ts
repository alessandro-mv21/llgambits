import { api, unwrap } from "../api/client";
import type { components } from "../api/schema";
import type { Cell } from "../board/geometry";
import type { Facing, Team } from "../content/types";
import { isDoc, type Doc, type EditorState } from "../editor/editor.svelte";
import { presentation } from "../presentation/presentation.svelte";
import type { ResolvedToken } from "../presentation/look";
import { displayName, project } from "../state/project.svelte";
import { isCell, type UnitList } from "./edit";

/**
 * A unit of a scenario as the server merged it with its unit model. Where it
 * stands is left out: the entry of the scenario says it, edit by edit.
 */
export type UnitView = Omit<components["schemas"]["UnitView"], "position">;

/** The units of a scenario as the server merged them. */
interface UnitViews {
  units: UnitView[];
  reserve: UnitView[];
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
  /**
   * What the server last said of this very unit, with the value of each
   * field and where it comes from; null before it has, and for a unit that
   * was added or renamed since.
   */
  view: UnitView | null;
}

const FACINGS: readonly string[] = ["up", "down", "left", "right"];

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
  views: UnitViews | null,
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
          view: known ?? null,
        },
      ];
    });
  });
}

/**
 * What the server says of the units of one scenario, fetched once for
 * everything that shows them.
 */
class UnitFeed {
  /** The last answer; null before there is one. */
  views = $state.raw<UnitViews | null>(null);

  #call = 0;
  #asked: { revision: number | undefined } | null = null;

  /**
   * Asks the server for the units, unless it was asked at this revision
   * already. An answer that a later request overtook is dropped.
   *
   * Args:
   *   scenario: Id of the scenario.
   *   revision: The project's revision.
   */
  load(scenario: string, revision: number | undefined): void {
    if (this.#asked?.revision === revision) return;
    const asked = { revision };
    this.#asked = asked;
    const mine = ++this.#call;
    unwrap(
      api.GET("/api/content/scenarios/{scenario_id}/units", {
        params: { path: { scenario_id: scenario } },
      }),
    ).then(
      (answer) => {
        if (mine === this.#call) this.views = answer;
      },
      () => {
        // The entries still say who the units are; the next component to
        // ask tries again.
        if (this.#asked === asked) this.#asked = null;
      },
    );
  }
}

const feeds = new WeakMap<EditorState, UnitFeed>();

/** The feed of the units of the scenario an editor holds, made on first use. */
function feedOf(editor: EditorState): UnitFeed {
  let feed = feeds.get(editor);
  if (feed === undefined) {
    feed = new UnitFeed();
    feeds.set(editor, feed);
  }
  return feed;
}

/**
 * The units of the scenario an editor holds, ready to draw. Call it while a
 * component is initialised: it asks the server for the units when the
 * component starts and again every time the project's revision changes (a
 * save, or a change of a model on disk). Everything that shows the units of
 * one scenario (the board, the cards, the outline, the table of sources)
 * shares one request. While there is no answer, or after a failed one, the
 * entries speak for themselves. It also gives the colour of each team's ring.
 *
 * Args:
 *   editor: Gives the editor of a scenario.
 */
export function useScene(editor: () => EditorState): {
  readonly units: SceneUnit[];
  readonly teamColours: Record<Team, string>;
} {
  // The feed has a derived of its own: a state made while a reaction runs
  // is not tracked by that same run, so the units could not follow its views.
  const feed = $derived(feedOf(editor()));
  $effect(() => {
    feed.load(editor().ref.id, project.summary?.revision);
  });

  const models = $derived(
    project.library
      .filter((entry) => entry.kind === "units")
      .map((entry) => ({ id: entry.id, name: displayName(entry) })),
  );
  const units = $derived(
    sceneUnits(editor().data, feed.views, (unit) =>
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
