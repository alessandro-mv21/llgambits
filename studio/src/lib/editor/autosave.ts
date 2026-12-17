/** Where an editor's edits are on their way to the file. */
export type SaveState = "saved" | "pending" | "saving" | "error" | "conflict";

/**
 * What `save` throws when the file is no longer the version the edits started
 * from: autosave then stops, and the user chooses between the file and their
 * version.
 */
export class Conflict extends Error {
  constructor(message: string) {
    super(message);
    this.name = "Conflict";
  }
}

/** What a save is asked to do besides writing the value. */
export interface SaveOptions {
  /** Overwrite the file even if it changed (the user kept their version). */
  force: boolean;
  /** The page is being left: send the request so that it outlives the page. */
  keepalive: boolean;
}

export interface AutosaveOptions<T> {
  /**
   * Writes a value. It throws `Conflict` when the file changed, and anything
   * else when the write failed.
   */
  save: (value: T, options: SaveOptions) => Promise<void>;
  /** Milliseconds without a change before the value is saved. */
  delay?: number;
  /** Called with every new state. */
  onstate?: (state: SaveState) => void;
}

/**
 * Saves the latest value of a document a moment after the last change.
 *
 * At most one save is on its way at a time; a change that comes meanwhile is
 * saved when that one ends, so the latest value always wins. The browser is
 * told to keep a save going when the page is left (`keepalive`; browsers cap
 * the size of such a request at 64 KiB, which a content file is far from).
 *
 * After a failed save the value is kept: the next change or `flush` tries
 * again. After a `Conflict` nothing is saved until the user picks `keepMine`
 * or `discard`.
 */
export function createAutosave<T>({
  save,
  delay = 400,
  onstate,
}: AutosaveOptions<T>) {
  let state: SaveState = "saved";
  let error: unknown = null;
  let latest: T | undefined;
  let dirty = false;
  let force = false;
  let keepalive = false;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let running: Promise<void> | null = null;

  const setState = (next: SaveState) => {
    if (next === state) return;
    state = next;
    onstate?.(next);
  };

  const cancelTimer = () => {
    if (timer !== null) clearTimeout(timer);
    timer = null;
  };

  // A function, so that what the loop learns of `state` is not narrowed away.
  const inConflict = () => state === "conflict";

  async function loop(): Promise<void> {
    while (dirty && !inConflict()) {
      const value = latest as T;
      dirty = false;
      setState("saving");
      try {
        await save(value, { force, keepalive });
        force = false;
        error = null;
      } catch (failure) {
        dirty = true;
        error = failure;
        if (!inConflict()) {
          setState(failure instanceof Conflict ? "conflict" : "error");
        }
        return;
      }
      // The user is still typing: the next save waits for the pause.
      if (timer !== null) break;
    }
    if (inConflict()) return;
    setState(dirty ? "pending" : "saved");
  }

  function drain(): Promise<void> {
    running ??= loop().finally(() => (running = null));
    return running;
  }

  function change(value: T): void {
    latest = value;
    dirty = true;
    if (state === "conflict") return;
    if (state !== "saving") setState("pending");
    cancelTimer();
    timer = setTimeout(() => {
      timer = null;
      void drain();
    }, delay);
  }

  async function flush(): Promise<void> {
    cancelTimer();
    if (state === "conflict") return;
    await drain();
  }

  const onHidden = () => {
    if (document.visibilityState === "hidden") void flush();
  };
  const onPageHide = () => {
    keepalive = true;
    void flush().finally(() => (keepalive = false));
  };
  document.addEventListener("visibilitychange", onHidden);
  window.addEventListener("pagehide", onPageHide);

  return {
    /** Where the edits are: `saved` when everything is in the file. */
    get state(): SaveState {
      return state;
    },
    /** Why the last save failed; null when it did not. */
    get error(): unknown {
      return error;
    },
    /** Takes a new value to save a moment from now. */
    change,
    /** Saves the pending value now; resolves when nothing is left to save. */
    flush,
    /**
     * Stops saving because the file changed under the edits (a save that
     * finds out says so itself); the edits wait for `keepMine` or `discard`.
     */
    conflict(): void {
      cancelTimer();
      if (state !== "conflict") setState("conflict");
    },
    /** After a conflict: saves the latest value over the file. */
    async keepMine(): Promise<void> {
      if (state !== "conflict") return;
      force = true;
      setState("pending");
      cancelTimer();
      await drain();
    },
    /** Forgets the edits that are not saved, as when the file is loaded. */
    discard(): void {
      cancelTimer();
      dirty = false;
      latest = undefined;
      error = null;
      force = false;
      if (state !== "saved") setState("saved");
    },
    /** Stops listening to the page and saves what is pending. */
    dispose(): Promise<void> {
      document.removeEventListener("visibilitychange", onHidden);
      window.removeEventListener("pagehide", onPageHide);
      return flush();
    },
  };
}

/** What `createAutosave` makes. */
export type Autosave<T> = ReturnType<typeof createAutosave<T>>;
