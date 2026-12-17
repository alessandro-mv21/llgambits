import { asApiError, type ApiError } from "../api/client";
import { project } from "../state/project.svelte";
import { tabKey, type Tab } from "../state/tabs.svelte";
import {
  Conflict,
  createAutosave,
  type Autosave,
  type SaveState,
} from "./autosave";
import { fieldOfChange, History, historyShortcut } from "./history";
import { parsePath, set } from "../forms/paths";

/** A document as the file holds it: a JSON object. */
export type Doc = Record<string, unknown>;

/** Where an editor is in loading its document. */
export type Phase = "loading" | "failed" | "unreadable" | "ready";

/** Whether a value is a JSON object, which is what a document is. */
export function isDoc(value: unknown): value is Doc {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export interface DocumentOptions {
  /** Milliseconds between the last edit and the save; see `createAutosave`. */
  delay?: number;
}

/** What a save asks of the server besides the document. */
export interface WriteRequest {
  /** The folder of the project the editor belongs to. */
  project: string;
  /** The hash of the file the edits started from. */
  baseHash: string;
  /** Overwrite the file even if it changed. */
  force: boolean;
  /** The page is being left: send the request so that it outlives the page. */
  keepalive: boolean;
}

/** Shown when the file changed on disk and was loaded again. */
const RELOADED = "The file changed on disk and was reloaded.";

/**
 * The text of a failed save, for people.
 *
 * Args:
 *   error: What `createAutosave` caught.
 */
function whyNotSaved(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

/**
 * A JSON file being edited: the part of an editor that does not depend on
 * what the file is.
 *
 * It holds the document as the designer is changing it, its undo history, and
 * where the edits are on their way to the file. Edits are saved a moment after
 * the last one by autosave, against the hash of the file they started from; a
 * file that changed under them is a conflict that the designer settles
 * (`loadFile` or `keepMine`). The state outlives the components that show it,
 * so that switching tabs keeps the history, and is ended with `dispose`.
 *
 * A subclass says how its file is read and written (`fetch`, `write`), what
 * it makes of an answer (`adopt`, `derive`) and the tab it is shown in
 * (`ref`); it calls `reload` once it is built.
 *
 * Type Args:
 *   V: What the server answers when the file is read; a save answers with the
 *     same, and the new revision.
 */
export abstract class SavedDocument<V extends { hash: string }> {
  /** The tab the document is shown in. */
  abstract readonly ref: Tab;
  /** How far loading got. */
  abstract readonly phase: Phase;

  /** The folder of the project the document belongs to. */
  readonly projectPath: string | null;

  /** The document being edited; null until it loads, or when the file is not a JSON object. */
  data: Doc | null = $state.raw(null);
  /** Why the document could not be loaded; null when it could. */
  loadError: ApiError | null = $state(null);

  /** Where the edits are on their way to the file. */
  saveState: SaveState = $state("saved");
  /** Why the last save failed, in words; null when it did not. */
  saveError: string | null = $state(null);
  /** What happened to the document that the designer did not do. */
  note = $state("");
  /** Why "Load the file" failed, in words; null when it did not. */
  conflictError: ApiError | null = $state(null);

  canUndo = $state(false);
  canRedo = $state(false);

  #history: History<Doc> | null = null;
  #baseHash = "";
  #rewriteExpected = false;
  #gestures = 0;
  #knownRevision: number;
  #loadCall = 0;
  readonly #autosave: Autosave<Doc>;

  constructor(options: DocumentOptions = {}) {
    this.projectPath = project.summary?.path ?? null;
    this.#knownRevision = project.summary?.revision ?? 0;
    this.#autosave = createAutosave<Doc>({
      save: (value, saveOptions) => this.#trackedSave(value, saveOptions),
      delay: options.delay,
      onstate: (state) => {
        this.saveState = state;
        this.saveError =
          state === "error"
            ? whyNotSaved(this.#autosave.error)
            : state === "conflict"
              ? "the file changed on disk"
              : null;
      },
    });
  }

  /** Reads the file from the server. */
  protected abstract fetch(): Promise<V>;

  /**
   * Writes the document over the file and answers with the file as written.
   * It throws the `ApiError` of a refusal; the base tells a file that changed
   * on disk from the others.
   */
  protected abstract write(
    value: Doc,
    request: WriteRequest,
  ): Promise<V & { revision: number }>;

  /**
   * Takes in what the server says of the file as it is now: sets `data` to
   * the document, or to null when the file is not one, and whatever else the
   * subclass keeps of the view. Called when the file is loaded, and again when
   * it changed on disk.
   */
  protected abstract adopt(view: V): void;

  /**
   * Takes in what the server says besides the document (the problems...),
   * when it says it of the document the editor has: the answer to the latest
   * save, and a look at a file that is the one the editor knows.
   */
  protected abstract derive(view: V): void;

  /** Called after an undo or a redo, whose document the subclass may have to settle on. */
  protected restored(): void {}

  /** Whether everything the designer did is in the file. */
  get saved(): boolean {
    return this.saveState === "saved";
  }

  /**
   * Whether edits are waiting that nothing will save by itself: the last
   * save failed, or the file changed under them. Closing the editor or the
   * page loses them.
   */
  get stuck(): boolean {
    return this.saveState === "error" || this.saveState === "conflict";
  }

  /** `tabKey` of the document's tab. */
  get key(): string {
    return tabKey(this.ref);
  }

  // ---- Loading ---------------------------------------------------------

  #adopt(view: V): void {
    this.loadError = null;
    this.#baseHash = view.hash;
    this.adopt(view);
  }

  /** Loads the document from the server, forgetting any error. */
  async reload(): Promise<void> {
    const call = ++this.#loadCall;
    this.loadError = null;
    try {
      const view = await this.fetch();
      if (call !== this.#loadCall) return;
      this.#adopt(view);
      if (this.data !== null) this.#startHistory(this.data);
    } catch (error) {
      if (call === this.#loadCall) this.loadError = asApiError(error);
    }
  }

  #startHistory(initial: Doc): void {
    this.#history = new History(initial);
    this.#syncHistory();
  }

  /**
   * Tells the editor the project's revision changed. When the file is not
   * what the editor last saw, it is loaded again if nothing is waiting to be
   * saved, and otherwise the edits are in conflict with it.
   *
   * What the file says is only trusted if no save of this editor overlapped
   * the request: a save in flight makes the answer older or newer than the
   * file the editor believes in. The request is made again once the save
   * has settled.
   */
  async onRevision(revision: number): Promise<void> {
    if (revision <= this.#knownRevision || this.phase === "loading") return;
    this.#knownRevision = revision;
    const call = ++this.#loadCall;
    let view: V;
    for (;;) {
      const epoch = this.#saveEpoch;
      try {
        view = await this.fetch();
      } catch {
        // The file may be gone; the library says so, and closes the tab.
        return;
      }
      if (call !== this.#loadCall) return;
      if (this.#saving === null && epoch === this.#saveEpoch) break;
      await this.#saving;
      if (call !== this.#loadCall) return;
    }
    const settled = this.#autosave.state === "saved";
    if (view.hash === this.#baseHash) {
      // Others' changes can alter the sentences and the problems. The file is
      // not the rewrite that is expected, which is still to come.
      if (settled) this.derive(view);
      return;
    }
    const rewritten = this.#rewriteExpected;
    this.#rewriteExpected = false;
    if (settled) {
      this.#adopt(view);
      if (this.data !== null) {
        // A rename's rewrite is not the designer's to undo: it would put the
        // old id back in a file the rest of the library has moved on from.
        if (rewritten) this.#startHistory(this.data);
        else this.#pushLoaded(this.data);
      }
      this.note = RELOADED;
    } else {
      this.#autosave.conflict();
    }
  }

  /**
   * Announces that a library operation is about to rewrite the file (a rename
   * changes the references in it). The next time the editor loads a file that
   * differs from the one it has (a revision that leaves the file as it was does
   * not count), it starts a new history from it instead of adding a step,
   * since the operation is not the designer's edit. Call `cancelRewrite` if the
   * operation fails.
   */
  expectRewrite(): void {
    this.#rewriteExpected = true;
  }

  /** The operation announced by `expectRewrite` did not happen. */
  cancelRewrite(): void {
    this.#rewriteExpected = false;
  }

  #pushLoaded(value: Doc): void {
    if (this.#history === null) this.#startHistory(value);
    else this.#history.push(value);
    this.#syncHistory();
  }

  // ---- Saving ----------------------------------------------------------

  /** The save in flight, as a promise that never fails; null when none is. */
  #saving: Promise<void> | null = null;
  /** Grows when a save starts and when it ends, to tell a save overlapped a request. */
  #saveEpoch = 0;

  async #trackedSave(
    value: Doc,
    options: { force: boolean; keepalive: boolean },
  ): Promise<void> {
    const run = this.#save(value, options);
    this.#saving = run.then(
      () => undefined,
      () => undefined,
    );
    this.#saveEpoch += 1;
    try {
      await run;
    } finally {
      this.#saveEpoch += 1;
      this.#saving = null;
    }
  }

  async #save(
    value: Doc,
    { force, keepalive }: { force: boolean; keepalive: boolean },
  ): Promise<void> {
    if (this.projectPath === null) {
      throw new Error("No project is open.");
    }
    let saved;
    try {
      saved = await this.write(value, {
        project: this.projectPath,
        baseHash: this.#baseHash,
        force,
        keepalive,
      });
    } catch (error) {
      const failure = asApiError(error);
      // The other 409, "Another project is open", is not about the file. The
      // two are told apart by the message of `src/studio/writes.py`, which a
      // server test pins; keep them in step.
      if (
        failure.status === 409 &&
        failure.message.endsWith("changed on disk")
      ) {
        throw new Conflict(failure.message);
      }
      throw failure;
    }
    this.#baseHash = saved.hash;
    this.#knownRevision = Math.max(this.#knownRevision, saved.revision);
    // Only the answer to the latest document says anything about it.
    if (value === this.data) this.derive(saved);
    void project.sync(saved.revision);
  }

  /**
   * Saves what is pending now, trying again after a failed save. Resolves
   * when nothing is left to try; `saveState` says whether everything is in
   * the file.
   */
  flush(): Promise<void> {
    return this.#autosave.flush();
  }

  /** After a conflict: replaces the document with the file; the edits stay in the history. */
  async loadFile(): Promise<void> {
    this.conflictError = null;
    const call = ++this.#loadCall;
    try {
      const view = await this.fetch();
      if (call !== this.#loadCall) return;
      this.#autosave.discard();
      this.#adopt(view);
      if (this.data !== null) this.#pushLoaded(this.data);
      this.note =
        "Loaded the file from disk. Your edits are in the undo history.";
    } catch (error) {
      if (call === this.#loadCall) this.conflictError = asApiError(error);
    }
  }

  /** After a conflict: saves the document over the file. */
  keepMine(): Promise<void> {
    this.conflictError = null;
    return this.#autosave.keepMine();
  }

  /** Saves what is pending and stops watching the page; call when the editor is closed. */
  dispose(): Promise<void> {
    return this.#autosave.dispose();
  }

  // ---- Editing ---------------------------------------------------------

  /**
   * Takes a new document from a form, from the JSON view or from a gesture.
   *
   * Args:
   *   next: The new document; anything that is not an object, or is the one
   *     the editor has, is ignored.
   *   group: Names a gesture made of many edits, such as a stroke across the
   *     board, so that the whole of it is one undo step. Edits that follow one
   *     another with the same group merge, however long the gesture takes. The
   *     group ends when an edit with another group or with none arrives, or on
   *     an undo or a redo. Each gesture needs an id of its own: the id of a
   *     group that ended would join the next edit that carries it to the step
   *     before it, if nothing else was edited in between. Without a group,
   *     edits to one field made less than a second apart merge by themselves
   *     (see `History`).
   */
  edit(next: unknown, group?: string): void {
    if (this.data === null || !isDoc(next) || Object.is(next, this.data))
      return;
    if (group === undefined) {
      this.commit(next, fieldOfChange(this.data, next));
    } else {
      // Prefixed, so that a gesture never joins the typing in a field.
      this.commit(next, `gesture:${group}`, Infinity);
    }
  }

  /**
   * A group id for `edit` that no other gesture of this editor has used, so
   * that a gesture starts a step of its own even when an earlier one ended with
   * the same id by coincidence (a component shown again has no memory of the
   * ids it gave). Give it to every edit of one gesture, and a new one to each
   * gesture.
   */
  gesture(): string {
    return String(++this.#gestures);
  }

  /** Puts a value at a path of the document. */
  editAt(path: string, value: unknown): void {
    if (this.data === null) return;
    this.edit(set(this.data, parsePath(path), value));
  }

  /**
   * Makes a document the current one and queues it for saving, as one step
   * of the history or merged with the one before it.
   *
   * Args:
   *   next: The new document.
   *   group: See `History.push`.
   *   window: See `History.push`.
   */
  protected commit(next: Doc, group?: string, window?: number): void {
    this.data = next;
    this.#history?.push(next, group, window);
    this.#syncHistory();
    this.note = "";
    this.#autosave.change(next);
  }

  #syncHistory(): void {
    this.canUndo = this.#history?.canUndo ?? false;
    this.canRedo = this.#history?.canRedo ?? false;
  }

  /** Goes back one step. */
  undo(): void {
    this.#restore(this.#history?.undo() ?? null);
  }

  /** Does an undone step again. */
  redo(): void {
    this.#restore(this.#history?.redo() ?? null);
  }

  #restore(value: Doc | null): void {
    if (value === null) return;
    this.data = value;
    this.#syncHistory();
    this.restored();
    this.note = "";
    this.#autosave.change(value);
  }

  /**
   * Handles Ctrl+Z, Ctrl+Shift+Z and Ctrl+Y (and Cmd on a Mac) from the
   * keyboard: the editor's history is used even inside a text field, where
   * the browser would undo its own.
   */
  handleKey(event: KeyboardEvent): void {
    const action = historyShortcut(event);
    if (action === null) return;
    event.preventDefault();
    if (action === "undo") this.undo();
    else this.redo();
  }
}

/** What the parts of the page that show where the edits are need of an editor of any file. */
export type SaveTracking = Pick<
  SavedDocument<{ hash: string }>,
  | "saveState"
  | "saveError"
  | "note"
  | "conflictError"
  | "flush"
  | "loadFile"
  | "keepMine"
>;
