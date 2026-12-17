/**
 * A scenario and the server's answers about it, for the tests of the board
 * editor: a 6 by 4 board with a few obstacles and a zone, four units on the
 * field (one of them not placed yet, one with no model) and one in the reserve.
 */
import type { Mock } from "vitest";
import type { Doc } from "../editor/editor.svelte";
import type { LibraryEntry } from "../state/project.svelte";

export const skirmish: Doc = {
  format: 2,
  id: "skirmish",
  name: "Skirmish",
  board: {
    width: 6,
    height: 4,
    obstacles: [
      [1, 0],
      [2, 0],
      [5, 3],
    ],
    zones: [{ zone: "fire", cell: [4, 3], turns: null }],
  },
  units: [
    { id: "knight", unit: "knight", team: "player", position: [0, 1] },
    { id: "archer", unit: "archer", team: "player" },
    { id: "goblin", unit: "goblin", team: "opponent", position: [5, 1] },
    { id: "rogue", name: "Rogue", team: "opponent", position: [5, 0] },
  ],
  reserve: [{ id: "scout", unit: "goblin", team: "opponent" }],
};

/** What the library lists: the zones the Zone tool offers. */
export const library: LibraryEntry[] = [
  { kind: "zones" as const, id: "fire", name: "Fire" },
  { kind: "zones" as const, id: "mud", name: null },
].map((entry) => ({
  ...entry,
  path: `content/zones/${entry.id}.json`,
  problems: 0,
  playable: null,
  unplayable_reason: null,
}));

const MODEL_NAMES: Record<string, string> = {
  knight: "Iron Knight",
  archer: "Ash Archer",
  goblin: "Goblin",
};

/** The answer of `GET /api/content/scenarios/{id}/units`: the names of the models. */
export function unitsOf(data: Doc) {
  const view = (entry: Doc, index: number) => ({
    index,
    id: String(entry.id),
    name: String(entry.name ?? MODEL_NAMES[String(entry.unit)] ?? entry.id),
    team: entry.team,
    model: typeof entry.unit === "string" ? entry.unit : null,
    position: entry.position ?? null,
    facing: entry.facing ?? null,
    values: {},
    sources: {},
    problems: [],
  });
  const of = (list: unknown) => (list as Doc[]).map(view);
  return {
    units: of(data.units),
    reserve: of(data.reserve ?? []),
    revision: 1,
  };
}

/** The answer of `GET /api/content/scenarios/{id}`. */
export function viewOf(
  data: Doc,
  hash: string,
  { uses = [], sentences = {} }: Pick<Answers, "uses" | "sentences"> = {},
) {
  return {
    kind: "scenarios",
    id: String(data.id),
    path: `content/scenarios/${String(data.id)}.json`,
    text: JSON.stringify(data),
    hash,
    data,
    summary: "A battle.",
    sentences,
    problems: [],
    uses,
    used_by: [],
  };
}

const ok = (data: unknown) => ({ data, response: new Response(null) });

/** A unit model: the layer under the units of `quarters`. */
export const fighter: Doc = {
  format: 2,
  id: "fighter",
  name: "Fighter",
  stats: { max_hp: 100, attack: 20, defence: 5, speed: 100, movement_range: 2 },
  skills: ["attack", "guard", "heal_half"],
};

/**
 * A scenario of two fighters (the first replaces the name and the skills of
 * its model, the second its attack), and a unit whose model does not exist.
 */
export const quarters: Doc = {
  format: 2,
  id: "two_vs_two",
  name: "Close quarters",
  units: [
    {
      id: "pippo",
      unit: "fighter",
      name: "Pippo",
      team: "player",
      skills: ["attack", "poison_dart"],
    },
    {
      id: "pluto",
      unit: "fighter",
      team: "player",
      stats: { attack: 25 },
    },
    { id: "ghost", unit: "lost_model", team: "opponent" },
  ],
};

/** The units route's answer for `quarters`, as the engine would give it. */
export function quartersViews(data: Doc) {
  const unit = (
    index: number,
    entry: Doc,
    values: Record<string, string | number | boolean | string[] | null>,
    sources: Record<string, string>,
    problems: string[] = [],
  ) => ({
    index,
    id: String(entry.id),
    name: String(values.name ?? entry.id),
    team: entry.team,
    model: entry.unit ?? null,
    position: null,
    facing: null,
    values,
    sources,
    problems,
  });
  const [pippo, pluto, ghost] = data.units as Doc[];
  return {
    units: [
      unit(
        0,
        pippo,
        {
          name: "Pippo",
          "stats.max_hp": 100,
          "stats.attack": 20,
          skills: ["attack", "poison_dart"],
          passives: [],
          "resources.ap.max": 10,
          hp: 100,
          readiness: 0,
          facing: null,
          boss: false,
        },
        {
          name: "scenario",
          "stats.max_hp": "model",
          "stats.attack": "model",
          skills: "scenario",
          passives: "default",
          "resources.ap.max": "every_unit",
          hp: "default",
          readiness: "default",
          facing: "default",
          boss: "default",
        },
      ),
      unit(
        1,
        pluto,
        {
          name: "Fighter",
          "stats.attack": 25,
          skills: ["attack", "guard", "heal_half"],
        },
        { name: "model", "stats.attack": "scenario", skills: "model" },
      ),
      unit(2, ghost, {}, {}, ['unit: unknown unit model "lost_model"']),
    ],
    reserve: [],
    revision: 1,
  };
}

/** What the mocked server says besides the scenario it holds. */
export interface Answers {
  /** The answer of the units route for a scenario; the names of `unitsOf` when omitted. */
  units?: (data: Doc) => unknown;
  /** The unit models, by id, as their files hold them. */
  models?: Record<string, Doc>;
  /** The definitions the scenario uses. */
  uses?: { kind: string; id: string }[];
  /** The sentence of each entry of the scenario, by its path. */
  sentences?: Record<string, string | null>;
}

/**
 * Makes the mocked API answer for a scenario that saves what it is given.
 *
 * Args:
 *   get: The mock of `api.GET`.
 *   put: The mock of `api.PUT`.
 *   initial: The scenario the server starts with.
 *   answers: What the server says besides the scenario.
 *
 * Returns:
 *   The server: its scenario now, and every document it was asked to save.
 */
export function serve(
  get: Mock,
  put: Mock,
  initial: Doc,
  answers: Answers = {},
) {
  const server = { data: initial, revision: 1, saved: [] as Doc[] };
  const hash = () => `h${server.revision}`;
  const viewOfScenario = () => viewOf(server.data, hash(), answers);
  get.mockReset();
  put.mockReset();
  get.mockImplementation(
    async (
      url: string,
      init?: { params?: { path?: { kind?: string; content_id?: string } } },
    ) => {
      if (url === "/api/library") return ok(library);
      if (url === "/api/problems") return ok([]);
      if (url.endsWith("/units")) {
        return ok((answers.units ?? unitsOf)(server.data));
      }
      const model = answers.models?.[init?.params?.path?.content_id ?? ""];
      if (init?.params?.path?.kind === "units" && model) {
        return ok({
          ...viewOf(model, "m1"),
          kind: "units",
          id: String(model.id),
        });
      }
      return ok(viewOfScenario());
    },
  );
  put.mockImplementation(
    async (_url: string, init: { body: { data: Doc } }) => {
      server.data = init.body.data;
      server.saved.push(server.data);
      server.revision += 1;
      return ok({ ...viewOfScenario(), revision: server.revision });
    },
  );
  return server;
}
