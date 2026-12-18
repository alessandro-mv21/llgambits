import { api, asApiError, unwrap, type ApiError } from "../api/client";
import type { components } from "../api/schema";
import { project } from "../state/project.svelte";

export type BattleView = components["schemas"]["BattleView"];
export type UnitInBattle = components["schemas"]["UnitInBattle"];
export type StatusView = components["schemas"]["StatusView"];
export type StateView = components["schemas"]["StateView"];
/** What starts a battle: the scenario, the seed of the dice and who plays each team. */
export type BattleSetup = components["schemas"]["NewBattle"];
/** A command of the unit in turn, as the server takes it. */
export type BattleCommand = components["schemas"]["PlayCommand"]["command"];

/**
 * Awaits a call that answers with a battle view. The client types a cell as
 * `number[]`, where the view's type has `[number, number]`: only the type
 * differs, so the answer is given the view's own.
 */
async function viewOf(
  call: Promise<{ data?: unknown; error?: unknown; response: Response }>,
): Promise<BattleView> {
  return (await unwrap(call)) as BattleView;
}

/** The controller that waits for the user, in place of a registered one. */
export const MANUAL = "manual";

/**
 * The battle the Play screen shows, and the calls that change it.
 *
 * The server holds the battle and decides everything; this keeps the last
 * view it sent. One request is in flight at a time: a call made meanwhile
 * waits for the ones before it, so that two clicks never race each other. A
 * call the server refuses leaves the view as it was and sets `error`.
 */
class BattleState {
  /** The battle at its cursor; null before one is started. */
  view: BattleView | null = $state.raw(null);
  /** Why the last call failed; null when it did not. */
  error: ApiError | null = $state(null);
  /** Names of the registered controllers, besides `manual`. */
  controllers: string[] = $state([]);
  /** Calls made and not answered yet, those waiting included. */
  #pending = $state(0);
  /** The path of the project the battle belongs to. */
  #project: string | null = null;
  /** Counts the times the battle was forgotten, so that late answers can tell. */
  #epoch = 0;
  #tail: Promise<unknown> = Promise.resolve();

  /** Whether a call is waiting for the server. */
  get busy(): boolean {
    return this.#pending > 0;
  }

  /** Lists the registered controllers. */
  async loadControllers(): Promise<void> {
    try {
      this.controllers = await unwrap(api.GET("/api/controllers"));
    } catch (error) {
      this.error = asApiError(error);
    }
  }

  /**
   * Starts a battle of the open project and holds its view, replacing the
   * battle there was.
   */
  async start(setup: BattleSetup): Promise<void> {
    const path = project.summary?.path;
    if (path === undefined) return;
    const epoch = this.#epoch;
    const view = await this.#send(() =>
      viewOf(
        api.POST("/api/battles", {
          params: { query: { project: path } },
          body: setup,
        }),
      ),
    );
    if (view === undefined) return;
    if (epoch !== this.#epoch) {
      void this.#drop(view.id, path);
      return;
    }
    const previous = this.view;
    if (previous !== null && this.#project !== null) {
      void this.#drop(previous.id, this.#project);
    }
    this.#project = path;
    this.view = view;
  }

  /** Carries out a command of the unit in turn. */
  command(command: BattleCommand): Promise<void> {
    return this.#act((id, query) =>
      viewOf(
        api.POST("/api/battles/{battle_id}/commands", {
          params: { path: { battle_id: id }, query },
          body: { command },
        }),
      ),
    );
  }

  /** Carries out one command: the next of the history, else a controller's. */
  step(): Promise<void> {
    return this.#act((id, query) =>
      viewOf(
        api.POST("/api/battles/{battle_id}/step", {
          params: { path: { battle_id: id }, query },
        }),
      ),
    );
  }

  /** Steps until the battle is over or a manual team has to command. */
  run(): Promise<void> {
    return this.#act((id, query) =>
      viewOf(
        api.POST("/api/battles/{battle_id}/run", {
          params: { path: { battle_id: id }, query },
        }),
      ),
    );
  }

  /** Moves the battle to a point of its history: `index` commands carried out. */
  goto(index: number): Promise<void> {
    return this.#act((id, query) =>
      viewOf(
        api.POST("/api/battles/{battle_id}/goto", {
          params: { path: { battle_id: id }, query },
          body: { index },
        }),
      ),
    );
  }

  /** Hides the last error. */
  dismissError(): void {
    this.error = null;
  }

  /**
   * Lets the battle go: the view is dropped at once and the session is
   * deleted on the server, which is not waited for and whose refusal does not
   * matter (it forgets its sessions itself when another project opens).
   */
  forget(): void {
    this.#epoch++;
    const view = this.view;
    this.view = null;
    this.error = null;
    if (view !== null && this.#project !== null) {
      void this.#drop(view.id, this.#project);
    }
    this.#project = null;
  }

  async #drop(id: string, path: string): Promise<void> {
    try {
      await api.DELETE("/api/battles/{battle_id}", {
        params: { path: { battle_id: id }, query: { project: path } },
      });
    } catch {
      // The session is gone or will be: nothing to tell the user.
    }
  }

  /** Makes a call on the held battle and holds the view it answers. */
  async #act(
    call: (id: string, query: { project: string }) => Promise<BattleView>,
  ): Promise<void> {
    const epoch = this.#epoch;
    const path = this.#project;
    const view = await this.#send(() => {
      // The battle at the time the call gets its turn, not when it was asked.
      const id = this.view?.id;
      return id === undefined || path === null
        ? Promise.resolve(undefined)
        : call(id, { project: path });
    });
    if (view !== undefined && epoch === this.#epoch) this.view = view;
  }

  /**
   * Runs a call after those before it. Its failure is kept in `error`, and
   * the call answers `undefined`; so does one that has nothing to ask.
   */
  #send<T>(call: () => Promise<T>): Promise<T | undefined> {
    this.#pending++;
    this.error = null;
    const result = this.#tail.then(call).catch((error: unknown) => {
      this.error = asApiError(error);
      return undefined;
    });
    this.#tail = result.then(() => {
      this.#pending--;
    });
    return result;
  }
}

export const battle = new BattleState();
