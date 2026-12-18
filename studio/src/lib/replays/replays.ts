import { api, ApiError, unwrap } from "../api/client";
import type { components } from "../api/schema";
import { battle, type BattleView } from "../play/battle.svelte";
import { project } from "../state/project.svelte";

/** A replay file of the project, or a file that does not read as one (`problem`). */
export type ReplayInfo = components["schemas"]["ReplayInfo"];
/** What playing a replay again says. */
export type Check = components["schemas"]["Check"];
/** The two checks of a replay: on its own contents and on the current ones. */
export type ReplayChecks = components["schemas"]["ReplayChecks"];
/** Where a battle first differs on the current contents, and a battle to go on from there. */
export type Changes = Omit<components["schemas"]["Changes"], "battle"> & {
  battle: BattleView;
};
/** What replay with changes starts from: a saved replay, or a battle in Play. */
export type ChangesSource = { replay: string } | { battle: string };

/** The folder of the open project; every call carries it. */
function projectPath(): string {
  const path = project.summary?.path;
  if (path === undefined) {
    throw new ApiError(0, { message: "No project is open." });
  }
  return path;
}

/** Lists the replays of the project, by name. */
export async function listReplays(): Promise<ReplayInfo[]> {
  return unwrap(
    api.GET("/api/replays", { params: { query: { project: projectPath() } } }),
  );
}

/**
 * Saves a battle up to its cursor as a replay. Throws an `ApiError` with
 * status 409 if the name exists and `replace` is false.
 */
export async function saveReplay(
  battleId: string,
  name: string,
  replace: boolean,
): Promise<ReplayInfo> {
  return unwrap(
    api.PUT("/api/replays/{name}", {
      params: { path: { name }, query: { project: projectPath(), replace } },
      body: { battle: battleId },
    }),
  );
}

/** Moves a replay to the trash. */
export async function deleteReplay(name: string): Promise<void> {
  await unwrap(
    api.DELETE("/api/replays/{name}", {
      params: { path: { name }, query: { project: projectPath() } },
    }),
  );
}

/**
 * Starts a battle on the contents of a replay and makes it the battle of the
 * Play screen, in place of the one there was.
 */
export async function openReplay(name: string): Promise<void> {
  const view = await unwrap(
    api.POST("/api/replays/{name}/open", {
      params: { path: { name }, query: { project: projectPath() } },
    }),
  );
  battle.adopt(view as BattleView);
}

/** Plays a replay again on its own contents and on the current ones. */
export async function checkReplay(name: string): Promise<ReplayChecks> {
  const checks = await unwrap(
    api.POST("/api/replays/{name}/check", {
      params: { path: { name }, query: { project: projectPath() } },
    }),
  );
  return { name, ...checks };
}

/** Checks every replay of the project, both ways. */
export async function checkAllReplays(): Promise<ReplayChecks[]> {
  return unwrap(
    api.POST("/api/replays/check", {
      params: { query: { project: projectPath() } },
    }),
  );
}

/**
 * Plays a replay, or a battle up to its cursor, on the current contents and
 * tells where it first differs. The answer holds a new battle on the
 * current contents that the server keeps: take it with `keepPlaying`, or let
 * it go with `discardChanges`.
 */
export async function changesOf(source: ChangesSource): Promise<Changes> {
  const query = { project: projectPath() };
  const answer =
    "replay" in source
      ? await unwrap(
          api.POST("/api/replays/{name}/changes", {
            params: { path: { name: source.replay }, query },
          }),
        )
      : await unwrap(
          api.POST("/api/battles/{battle_id}/changes", {
            params: { path: { battle_id: source.battle }, query },
          }),
        );
  return answer as Changes;
}

/** Makes the battle of a `Changes` the battle of the Play screen. */
export function keepPlaying(changes: Changes): void {
  battle.adopt(changes.battle);
}

/** Lets go of the battle of a `Changes` the user did not keep. */
export async function discardChanges(changes: Changes): Promise<void> {
  try {
    await api.DELETE("/api/battles/{battle_id}", {
      params: {
        path: { battle_id: changes.battle.id },
        query: { project: projectPath() },
      },
    });
  } catch {
    // The session is gone or will be: nothing to tell the user.
  }
}

/** The check of one side of a replay in words, for a table cell. */
export function checkText(check: Check): string {
  if (check.status === "same") return "Same";
  if (check.status === "error") return check.message ?? "Cannot be played";
  if (check.index === null) return "At the start";
  const why =
    check.reason === "refused"
      ? `refused: ${check.message ?? "not allowed"}`
      : "events differ";
  return `Diverges at command ${check.index + 1} (${why})`;
}

/** The default name for a replay of a battle: its scenario and seed. */
export function defaultReplayName(scenario: string, seed: number): string {
  return `${scenario}_${seed}`;
}
