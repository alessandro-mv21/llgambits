import { api, ApiError, asApiError, unwrap } from "../api/client";
import type { components } from "../api/schema";
import { battle, type BattleView } from "../play/battle.svelte";
import { project } from "../state/project.svelte";

/** A batch and what has finished of it. */
export type BatchView = components["schemas"]["BatchView"];
/** What starts a batch: the scenario, the seeds and a controller for each team. */
export type BatchSetup = components["schemas"]["NewBatch"];
/** The statistics of the finished battles of a batch. */
export type Summary = components["schemas"]["Summary"];

/** The folder of the open project; every call carries it. */
function projectPath(): string {
  const path = project.summary?.path;
  if (path === undefined) {
    throw new ApiError(0, { message: "No project is open." });
  }
  return path;
}

/**
 * The batch the Batch panel shows, and the calls that change it.
 *
 * The server plays the battles and counts them; this keeps the progress it
 * streams and the last view it sent. The state outlives the panel, which is
 * unmounted when another tab is shown: the panel calls `follow` when it shows
 * and `release` when it goes, and the batch goes on meanwhile.
 */
class BatchState {
  /** The batch at its last full view; null before the first one finishes. */
  view: BatchView | null = $state.raw(null);
  /** What the batch started last was set up with; null before one is started. */
  setup: BatchSetup | null = $state.raw(null);
  /** Id of the batch started last; null before one is started. */
  id: string | null = $state(null);
  /** Battles finished, as the stream last said. */
  done = $state(0);
  /** Battles the batch plays. */
  total = $state(0);
  /** Whether the batch is still playing battles. */
  running = $state(false);
  /** Why the last call failed; null when it did not. */
  error: ApiError | null = $state(null);
  /** The path of the project the batch belongs to. */
  #project: string | null = null;
  #source: EventSource | null = null;

  /** Starts a batch of the open project, replacing the one there was. */
  async start(setup: BatchSetup): Promise<void> {
    const path = projectPath();
    this.release();
    this.error = null;
    try {
      const { id } = await unwrap(
        api.POST("/api/batches", {
          params: { query: { project: path } },
          body: setup,
        }),
      );
      this.view = null;
      this.setup = setup;
      this.#project = path;
      this.id = id;
      this.done = 0;
      this.total = setup.seeds.count;
      this.running = true;
      this.follow();
    } catch (failure) {
      this.error = asApiError(failure);
    }
  }

  /**
   * Follows the progress of the batch, if it is running and the stream is not
   * open. A batch of another project is forgotten.
   */
  follow(): void {
    if (this.#project !== null && this.#project !== project.summary?.path) {
      this.#forget();
    }
    if (this.id === null || !this.running || this.#source !== null) return;
    const id = this.id;
    const source = new EventSource(
      `/api/batches/${id}/events?project=${encodeURIComponent(projectPath())}`,
    );
    this.#source = source;
    source.addEventListener("progress", (event) => {
      const data = JSON.parse((event as MessageEvent<string>).data) as {
        done: number;
        total: number;
      };
      this.done = data.done;
      this.total = data.total;
    });
    source.addEventListener("finished", () => {
      this.release();
      void this.#refresh(id);
    });
    // The server ends a stream only after `finished`; any other end is a
    // broken connection, which must not reconnect on its own.
    source.onerror = () => {
      if (this.#source !== source) return;
      this.release();
      void this.#refresh(id);
    };
  }

  /** Closes the stream; the batch itself goes on. */
  release(): void {
    this.#source?.close();
    this.#source = null;
  }

  /**
   * Stops the batch: the battles not started are not played. If the server
   * refuses, the batch goes on and is followed again.
   */
  async cancel(): Promise<void> {
    const id = this.id;
    if (id === null) return;
    this.release();
    this.error = null;
    try {
      this.#hold(
        await unwrap(
          api.DELETE("/api/batches/{batch_id}", {
            params: {
              path: { batch_id: id },
              query: { project: projectPath() },
            },
          }),
        ),
      );
    } catch (failure) {
      this.error = asApiError(failure);
      this.follow();
    }
  }

  /**
   * Starts a battle on the recording of one battle of the batch and makes it
   * the battle of the Play screen. Throws an `ApiError` if the server refuses.
   */
  async open(seed: number): Promise<void> {
    if (this.id === null) return;
    const view = await unwrap(
      api.POST("/api/batches/{batch_id}/battles/{seed}/open", {
        params: {
          path: { batch_id: this.id, seed },
          query: { project: projectPath() },
        },
      }),
    );
    battle.adopt(view as BattleView);
  }

  /** The address of the JSON file of the batch; null before one is started. */
  get exportUrl(): string | null {
    const path = project.summary?.path;
    if (this.id === null || path === undefined) return null;
    return `/api/batches/${this.id}/export?project=${encodeURIComponent(path)}`;
  }

  /** Forgets the batch and its stream. */
  forget(): void {
    this.#forget();
    this.error = null;
  }

  async #refresh(id: string): Promise<void> {
    try {
      const view = await unwrap(
        api.GET("/api/batches/{batch_id}", {
          params: { path: { batch_id: id }, query: { project: projectPath() } },
        }),
      );
      if (this.id === id) this.#hold(view);
    } catch (failure) {
      if (this.id === id) {
        this.running = false;
        this.error = asApiError(failure);
      }
    }
  }

  #hold(view: BatchView): void {
    this.view = view;
    this.done = view.done;
    this.total = view.total;
    this.running = view.running;
  }

  #forget(): void {
    this.release();
    this.view = null;
    this.setup = null;
    this.id = null;
    this.done = 0;
    this.total = 0;
    this.running = false;
    this.#project = null;
  }
}

/** The batch of the Batch panel. */
export const batch = new BatchState();
