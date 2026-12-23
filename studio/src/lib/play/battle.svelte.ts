import { api, asApiError, unwrap, type ApiError } from "../api/client";
import type { components } from "../api/schema";
import { project } from "../state/project.svelte";
import { dialogueOf } from "./log";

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

/** What a command would do: the events it adds and the units after it. */
export type Preview = components["schemas"]["Preview"];
export type EventView = components["schemas"]["EventView"];
/** A statistic of a unit and the parts it is made of. */
export type StatView = components["schemas"]["StatView"];
/** What the unit in turn can be told to do. */
export type LegalCommands = components["schemas"]["LegalCommands"];

/** The controller that waits for the user, in place of a registered one. */
export const MANUAL = "manual";

/** How fast automatic play goes: `off` does not wait between commands. */
export type Speed = "off" | "normal" | "fast";

/** Milliseconds automatic play waits after a command, by speed. */
export const STEP_MS = { normal: 600, fast: 200 } as const;

/** Milliseconds automatic play waits after a command that speaks, by speed. */
export const DIALOGUE_MS = { normal: 2000, fast: 700 } as const;

/**
 * Whether `step` has something to carry out: the battle is not over, and
 * either a command of the history is left or a controller is due.
 */
export function canAdvance(view: BattleView): boolean {
  if (view.due === "over") return false;
  return !(view.due === "manual" && view.cursor === view.total);
}

/**
 * The battle the Play screen shows, and the calls that change it.
 *
 * The server holds the battle and decides everything; this keeps the last
 * view it sent. One request is in flight at a time: a call made meanwhile
 * waits for the ones before it, so that two clicks never race each other. A
 * call the server refuses leaves the view as it was and sets `error`; one for
 * a battle the server no longer has sets `lost` instead.
 */
class BattleState {
  /** The battle at its cursor; null before one is started. */
  view: BattleView | null = $state.raw(null);
  /** Why the last call failed; null when it did not. */
  error: ApiError | null = $state(null);
  /**
   * Whether the server no longer has the battle (it restarted or opened the
   * project again): the view is kept, to start the same battle again.
   */
  lost = $state(false);
  /** Names of the registered controllers, besides `manual`. */
  controllers: string[] = $state([]);
  /** How fast automatic play goes. */
  speed: Speed = $state("normal");
  /** Whether automatic play is going: the battle steps on its own. */
  running = $state(false);
  /** Calls made and not answered yet, those waiting included. */
  #pending = $state(0);
  /** The path of the project the battle belongs to. */
  #project: string | null = null;
  /** Counts the times the battle was forgotten, so that late answers can tell. */
  #epoch = 0;
  /** Counts the starts and stops of automatic play, so that a stopped one can tell. */
  #play = 0;
  /** Ends the wait of automatic play between two commands. */
  #wake: (() => void) | null = null;
  /** The revision of the project when the view was taken. */
  #revision: number | undefined;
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
    this.pause();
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
    this.#hold(view);
  }

  /**
   * Takes a view the server made on its own (a replay opened, a battle played
   * again on the current contents) as the battle, forgetting the one there
   * was. The view's session is the server's to keep until the battle goes.
   */
  adopt(view: BattleView): void {
    const path = project.summary?.path;
    if (path === undefined) return;
    this.forget();
    this.#project = path;
    this.#hold(view);
  }

  /** Starts the same battle again, with the contents the project has now. */
  async restart(): Promise<void> {
    const view = this.view;
    if (view === null) return;
    await this.start({
      scenario: view.scenario,
      seed: view.seed,
      controllers: view.controllers,
    });
  }

  /**
   * Asks the server for the battle again if the project changed since the
   * view was taken: the view then says whether the battle is stale.
   */
  async followProject(): Promise<void> {
    if (this.view === null || project.summary?.revision === this.#revision) {
      return;
    }
    await this.#act((id, query) =>
      viewOf(
        api.GET("/api/battles/{battle_id}", {
          params: { path: { battle_id: id }, query },
        }),
      ),
    );
  }

  /** Carries out a command of the unit in turn; automatic play stops. */
  command(command: BattleCommand): Promise<void> {
    this.pause();
    return this.#act((id, query) =>
      viewOf(
        api.POST("/api/battles/{battle_id}/commands", {
          params: { path: { battle_id: id }, query },
          body: { command },
        }),
      ),
    );
  }

  /**
   * Carries out one command: the next of the history, else a controller's.
   * Automatic play stops.
   */
  step(): Promise<void> {
    this.pause();
    return this.#step();
  }

  /**
   * Steps until the battle is over or a manual team has to command, in one
   * call. Automatic play stops.
   */
  run(): Promise<void> {
    this.pause();
    return this.#run();
  }

  /**
   * Moves the battle to a point of its history: `index` commands carried
   * out. Automatic play stops.
   */
  goto(index: number): Promise<void> {
    this.pause();
    return this.#act((id, query) =>
      viewOf(
        api.POST("/api/battles/{battle_id}/goto", {
          params: { path: { battle_id: id }, query },
          body: { index },
        }),
      ),
    );
  }

  /**
   * Asks what a command would do. The call does not go through the queue: a
   * preview does not wait for the commands before it, and none waits for it.
   * It answers `undefined`, without setting `error`, when the server refuses
   * (a preview is a hint), has nothing to ask or the battle is forgotten
   * meanwhile.
   */
  async preview(command: BattleCommand): Promise<Preview | undefined> {
    return this.#ask((id, query) =>
      unwrap(
        api.POST("/api/battles/{battle_id}/preview", {
          params: { path: { battle_id: id }, query },
          body: { command },
        }),
      ).then((preview) => preview as Preview),
    );
  }

  /** Breaks down the statistics of a unit; answers like `preview`. */
  stats(unit: string): Promise<StatView[] | undefined> {
    return this.#ask((id, query) =>
      unwrap(
        api.GET("/api/battles/{battle_id}/units/{unit_id}/stats", {
          params: { path: { battle_id: id, unit_id: unit }, query },
        }),
      ),
    );
  }

  /**
   * Starts automatic play: the battle steps on its own, waiting between
   * commands as `speed` says (longer after one that speaks), until it is
   * paused, the battle is over, a manual team has to command or a call fails.
   * With speed `off` it runs to there in one call. Does nothing while it is
   * going or when there is nothing to carry out.
   */
  play(): void {
    if (this.running || this.view === null || !canAdvance(this.view)) return;
    this.running = true;
    void this.#loop(++this.#play);
  }

  /** Stops automatic play; a command already asked for is carried out. */
  pause(): void {
    this.#play++;
    this.running = false;
    this.#wake?.();
  }

  /** Takes the held battle for one the server no longer has. */
  markLost(): void {
    if (this.view === null) return;
    this.pause();
    this.error = null;
    this.lost = true;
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
    this.pause();
    this.#epoch++;
    const view = this.view;
    this.view = null;
    this.error = null;
    this.lost = false;
    if (view !== null && this.#project !== null) {
      void this.#drop(view.id, this.#project);
    }
    this.#project = null;
  }

  /** Holds a view, and the revision of the project it was taken at. */
  #hold(view: BattleView): void {
    this.view = view;
    this.lost = false;
    this.#revision = project.summary?.revision;
  }

  #step(): Promise<void> {
    return this.#act((id, query) =>
      viewOf(
        api.POST("/api/battles/{battle_id}/step", {
          params: { path: { battle_id: id }, query },
        }),
      ),
    );
  }

  #run(): Promise<void> {
    return this.#act((id, query) =>
      viewOf(
        api.POST("/api/battles/{battle_id}/run", {
          params: { path: { battle_id: id }, query },
        }),
      ),
    );
  }

  /** Waits, unless automatic play is paused meanwhile. */
  #sleep(ms: number): Promise<void> {
    return new Promise((resolve) => {
      const done = () => {
        clearTimeout(timer);
        this.#wake = null;
        resolve();
      };
      const timer = setTimeout(done, ms);
      this.#wake = done;
    });
  }

  /** The body of `play`; `id` tells it whether it was stopped. */
  async #loop(id: number): Promise<void> {
    const going = () => this.#play === id;
    try {
      while (going() && this.view !== null && canAdvance(this.view)) {
        const speed = this.speed;
        if (speed === "off") {
          await this.#run();
          return;
        }
        await this.#step();
        if (
          !going() ||
          this.error !== null ||
          this.lost ||
          this.view === null
        ) {
          return;
        }
        const speaks = dialogueOf(this.view.log).length > 0;
        await this.#sleep((speaks ? DIALOGUE_MS : STEP_MS)[speed]);
      }
    } finally {
      if (going()) this.running = false;
    }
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

  /** Makes a query outside the queue; its answer, if it still means something. */
  async #ask<T>(
    call: (id: string, query: { project: string }) => Promise<T>,
  ): Promise<T | undefined> {
    const epoch = this.#epoch;
    const id = this.view?.id;
    const path = this.#project;
    if (id === undefined || path === null) return undefined;
    try {
      const answer = await call(id, { project: path });
      return epoch === this.#epoch ? answer : undefined;
    } catch {
      return undefined;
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
    if (epoch !== this.#epoch) return;
    if (view !== undefined) this.#hold(view);
    // The calls on the held battle have no other 404 than its session's.
    else if (this.error?.status === 404) this.markLost();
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
