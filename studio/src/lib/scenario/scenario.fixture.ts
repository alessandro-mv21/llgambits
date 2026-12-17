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
export function viewOf(data: Doc, hash: string) {
  return {
    kind: "scenarios",
    id: String(data.id),
    path: `content/scenarios/${String(data.id)}.json`,
    text: JSON.stringify(data),
    hash,
    data,
    summary: "A battle.",
    sentences: {},
    problems: [],
    uses: [],
    used_by: [],
  };
}

const ok = (data: unknown) => ({ data, response: new Response(null) });

/**
 * Makes the mocked API answer for a scenario that saves what it is given.
 *
 * Args:
 *   get: The mock of `api.GET`.
 *   put: The mock of `api.PUT`.
 *   initial: The scenario the server starts with.
 *
 * Returns:
 *   The server: its scenario now, and every document it was asked to save.
 */
export function serve(get: Mock, put: Mock, initial: Doc) {
  const server = { data: initial, revision: 1, saved: [] as Doc[] };
  const hash = () => `h${server.revision}`;
  get.mockReset();
  put.mockReset();
  get.mockImplementation(async (url: string) => {
    if (url === "/api/library") return ok(library);
    if (url === "/api/problems") return ok([]);
    if (url.endsWith("/units")) return ok(unitsOf(server.data));
    return ok(viewOf(server.data, hash()));
  });
  put.mockImplementation(
    async (_url: string, init: { body: { data: Doc } }) => {
      server.data = init.body.data;
      server.saved.push(server.data);
      server.revision += 1;
      return ok({ ...viewOf(server.data, hash()), revision: server.revision });
    },
  );
  return server;
}
