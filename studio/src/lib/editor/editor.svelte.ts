import { SvelteMap } from "svelte/reactivity";
import { api, asApiError, unwrap, type ApiError } from "../api/client";
import { kindSchemas } from "../content/schemas";
import { choicesFromLibrary, type Choices } from "../forms/choices";
import { get, move, parsePath, remove, set } from "../forms/paths";
import {
  blank,
  describe,
  link,
  variantLabel,
  type JsonSchema,
} from "../forms/schema";
import { isKind, type Kind } from "../kinds";
import type { UnitViews } from "../scenario/scene.svelte";
import { project, type Problem } from "../state/project.svelte";
import { tabKey, type TabRef } from "../state/tabs.svelte";
import {
  Conflict,
  createAutosave,
  type Autosave,
  type SaveState,
} from "./autosave";
import { fieldOfChange, History, historyShortcut } from "./history";
import { entryOfField, LAYOUTS, type EntryListLayout } from "./layouts";
import type { ContentView } from "../library/content.svelte";

/** A definition as the file holds it: a JSON object. */
export type Doc = Record<string, unknown>;

/** What is wrong with a field, as the server says it. */
export type FieldProblem = Pick<Problem, "field" | "message">;

/** Where an editor is in loading its definition. */
export type Phase = "loading" | "failed" | "unreadable" | "ready";

export interface EditorOptions {
  /** Milliseconds between the last edit and the save; see `createAutosave`. */
  delay?: number;
}

/** Whether a value is a JSON object, which is what a definition is. */
export function isDoc(value: unknown): value is Doc {
  return typeof value === "object" && value !== null && !Array.isArray(value);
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
 * One definition being edited.
 *
 * It holds the document as the designer is changing it, the undo history,
 * which entry is selected, and what the server last said about the document
 * (the sentences of the entries, the problems, the summary). Edits are saved
 * a moment after the last one by autosave; the server's answer to a save is
 * what refreshes the sentences and the problems.
 *
 * Every change to the document goes through `edit`, `editAt` or one of the
 * entry operations, each of which is one step of the history (typing in one
 * field is a single step). Library operations (rename, delete) are not part of
 * it. The state outlives the components that show it, so that switching tabs
 * keeps the history, and is ended with `dispose`.
 */
export class EditorState {
  readonly ref: { kind: Kind; id: string };
  /** The folder of the project the definition belongs to. */
  readonly projectPath: string | null;

  /** The document being edited; null until it loads, or when the file is not a JSON object. */
  data: Doc | null = $state.raw(null);
  /** The file's text; set only when it is not a JSON object, to show it. */
  text: string | null = $state(null);
  /** Why the definition could not be loaded; null when it could. */
  loadError: ApiError | null = $state(null);
  /** The path of the file, relative to the project. */
  path = $state("");
  /** What the definition is and does; null when it is incomplete. */
  summary: string | null = $state(null);
  /** The contents this one names. */
  uses: readonly TabRef[] = $state.raw([]);
  /** The contents that name this one. */
  usedBy: readonly TabRef[] = $state.raw([]);
  /** A sentence for each entry by its path (`effects[0]`); null when it is incomplete. */
  sentences: Readonly<Record<string, string | null>> = $state.raw({});
  /** The problems of the file, as the server last said, kept in step with the entries. */
  problems: readonly FieldProblem[] = $state.raw([]);

  /**
   * What the server says of the units of a scenario, merged with their unit
   * models; null before it has, and for a definition that is not a scenario.
   * `loadUnits` asks for it.
   */
  unitViews: UnitViews | null = $state.raw(null);

  /** What is selected: the empty string for the definition itself, or the path of an entry. */
  selected = $state("");
  /** How many times `select` was called; it changes even when the same entry is selected again. */
  selections = $state(0);
  /** Whether Properties shows the JSON of what is selected instead of its form. */
  showJson = $state(false);
  /** A field to focus, as a path inside what is selected; Properties takes it. */
  focusRequest: { field: string } | null = $state(null);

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

  /** How far loading got. */
  phase: Phase = $derived(
    this.data !== null
      ? "ready"
      : this.loadError !== null
        ? "failed"
        : this.text !== null
          ? "unreadable"
          : "loading",
  );

  /** What references in the document can point to: the library, and the scenario's own units, variables and objectives. */
  choices: Choices = $derived.by(() => {
    const choices = choicesFromLibrary(project.library);
    if (this.ref.kind !== "scenarios" || this.data === null) return choices;
    const named = (value: unknown) =>
      (Array.isArray(value) ? value : []).filter(isDoc).map((item) => ({
        id: String(item.id ?? ""),
        label: String(item.name ?? item.id ?? ""),
      }));
    const variables = isDoc(this.data.variables)
      ? Object.keys(this.data.variables).map((id) => ({ id, label: id }))
      : [];
    return {
      ...choices,
      unit: [...named(this.data.units), ...named(this.data.reserve)],
      variables,
      objectives: named(this.data.objectives),
    };
  });

  #history: History<Doc> | null = null;
  #baseHash = "";
  #rewriteExpected = false;
  #gestures = 0;
  #knownRevision: number;
  #loadCall = 0;
  #unitsCall = 0;
  #unitsAsked: { revision: number | undefined } | null = null;
  readonly #autosave: Autosave<Doc>;

  constructor(ref: { kind: Kind; id: string }, options: EditorOptions = {}) {
    this.ref = { kind: ref.kind, id: ref.id };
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
    void this.reload();
  }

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

  /** `tabKey` of the definition. */
  get key(): string {
    return tabKey(this.ref);
  }

  /** The lists of the definition that the centre shows entry by entry. */
  get lists(): readonly EntryListLayout[] {
    return LAYOUTS[this.ref.kind].lists;
  }

  /** The schema of this kind of content. */
  get schema(): JsonSchema {
    return kindSchemas[this.ref.kind];
  }

  // ---- Loading ---------------------------------------------------------

  async #fetch(): Promise<ContentView> {
    return unwrap(
      api.GET("/api/content/{kind}/{content_id}", {
        params: { path: { kind: this.ref.kind, content_id: this.ref.id } },
      }),
    );
  }

  /** Takes in what the server says about the file as it is now. */
  #adopt(view: ContentView): void {
    this.loadError = null;
    this.#baseHash = view.hash;
    this.path = view.path;
    this.#derive(view);
    if (isDoc(view.data)) {
      this.data = view.data;
      this.text = null;
      this.#clampSelected();
    } else {
      this.data = null;
      this.text = view.text;
    }
  }

  /** Takes in what the server says besides the document: sentences, problems... */
  #derive(
    view: Pick<
      ContentView,
      "summary" | "sentences" | "problems" | "uses" | "used_by"
    >,
  ): void {
    this.summary = view.summary;
    this.sentences = view.sentences;
    this.problems = view.problems.map(({ field, message }) => ({
      field,
      message,
    }));
    this.uses = view.uses.map(({ kind, id }) => ({ kind, id }));
    this.usedBy = view.used_by.map(({ kind, id }) => ({ kind, id }));
  }

  /** Loads the definition from the server, forgetting any error. */
  async reload(): Promise<void> {
    const call = ++this.#loadCall;
    this.loadError = null;
    try {
      const view = await this.#fetch();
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
    let view: ContentView;
    for (;;) {
      const epoch = this.#saveEpoch;
      try {
        view = await this.#fetch();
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
      if (settled) this.#derive(view);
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
      saved = await unwrap(
        api.PUT("/api/content/{kind}/{content_id}", {
          params: { path: { kind: this.ref.kind, content_id: this.ref.id } },
          body: {
            project: this.projectPath,
            base_hash: this.#baseHash,
            data: value,
            force,
          },
          keepalive,
        }),
      );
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
    if (value === this.data) this.#derive(saved);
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
      const view = await this.#fetch();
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
      this.#commit(next, fieldOfChange(this.data, next));
    } else {
      // Prefixed, so that a gesture never joins the typing in a field.
      this.#commit(next, `gesture:${group}`, Infinity);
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

  #commit(next: Doc, group?: string, window?: number): void {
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
    this.#clampSelected();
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

  // ---- Entries ---------------------------------------------------------

  /** The entries of a list of the document. */
  entries(list: string): readonly unknown[] {
    const value = this.data?.[list];
    return Array.isArray(value) ? value : [];
  }

  /** The schema of an entry of a list, linked, as a form takes it. */
  itemSchema(list: string): JsonSchema {
    const property = describe(link(this.schema));
    const node = property.kind === "object" ? property.properties[list] : null;
    const shape = node ? describe(node) : null;
    if (shape?.kind !== "list") throw new Error(`${list} is not a list`);
    return shape.item;
  }

  /** The names of the types an entry of a list can be of, when it can be of several; null otherwise. */
  variantsOf(list: string): string[] | null {
    const shape = describe(this.itemSchema(list));
    return shape.kind === "union"
      ? shape.members.map((_, i) => variantLabel(this.itemSchema(list), i))
      : null;
  }

  /**
   * Selects the definition itself (the empty string) or an entry by its
   * path, and counts it in `selections`, so that whoever shows the selection
   * can bring it forward.
   */
  select(path: string): void {
    this.selected = path;
    this.selections += 1;
  }

  /**
   * Asks the server for the units of a scenario, unless that was done at
   * this revision already, so that everything that shows the units can call
   * it and the server is asked once. Nothing is asked for another kind of
   * definition or before the scenario has loaded; the calls that come
   * after a failed request ask again. An answer that a later request
   * overtook is dropped.
   *
   * Args:
   *   revision: The project's revision.
   */
  loadUnits(revision: number | undefined): void {
    if (this.ref.kind !== "scenarios" || this.phase !== "ready") return;
    if (this.#unitsAsked !== null && this.#unitsAsked.revision === revision) {
      return;
    }
    const asked = { revision };
    this.#unitsAsked = asked;
    const mine = ++this.#unitsCall;
    unwrap(
      api.GET("/api/content/scenarios/{scenario_id}/units", {
        params: { path: { scenario_id: this.ref.id } },
      }),
    ).then(
      (answer) => {
        if (mine === this.#unitsCall) this.unitViews = answer;
      },
      () => {
        // The entries still say who the units are.
        if (this.#unitsAsked === asked) this.#unitsAsked = null;
      },
    );
  }

  #clampSelected(): void {
    if (
      this.selected !== "" &&
      this.data !== null &&
      get(this.data, parsePath(this.selected)) === undefined
    ) {
      this.selected = "";
    }
  }

  /**
   * Adds an entry to the end of a list and selects it.
   *
   * Args:
   *   list: The list.
   *   variant: For a list whose entries can be of several types, the index of
   *     the one to add; the first when omitted.
   */
  addEntry(list: string, variant?: number): void {
    if (this.data === null) return;
    const item = this.itemSchema(list);
    const shape = describe(item);
    const node = shape.kind === "union" ? shape.members[variant ?? 0] : item;
    const items = this.entries(list);
    this.#reindex(list, [...items.map((_, i) => i), null]);
    this.selected = `${list}[${items.length}]`;
    this.#commit(set(this.data, [list], [...items, blank(node)]));
  }

  /** Copies an entry just below itself, with a new id if it has one, and selects the copy. */
  duplicateEntry(list: string, index: number): void {
    const items = this.entries(list);
    if (this.data === null || index >= items.length) return;
    const copy: unknown = JSON.parse(JSON.stringify(items[index]));
    if (isDoc(copy) && typeof copy.id === "string") {
      const taken = items.map((item) => (isDoc(item) ? item.id : null));
      let n = 2;
      while (taken.includes(`${copy.id}_${n}`)) n += 1;
      copy.id = `${copy.id}_${n}`;
    }
    const order: (number | null)[] = items.map((_, i) => i);
    order.splice(index + 1, 0, index);
    this.#reindex(list, order);
    this.selected = `${list}[${index + 1}]`;
    this.#commit(set(this.data, [list], items.toSpliced(index + 1, 0, copy)));
  }

  /** Takes an entry out of its list; if it was selected, the definition is. */
  deleteEntry(list: string, index: number): void {
    const items = this.entries(list);
    if (this.data === null || index >= items.length) return;
    const order: (number | null)[] = items.map((_, i) => i);
    order.splice(index, 1);
    this.#follow(list, order, (was) => was !== index);
    this.#reindex(list, order);
    this.#commit(remove(this.data, [list, index]));
  }

  /** Moves an entry to another place in its list; the selection and the sentences go with it. */
  moveEntry(list: string, from: number, to: number): void {
    if (this.data === null) return;
    const next = move(this.data, [list], from, to);
    if (next === this.data) return;
    const order: (number | null)[] = this.entries(list).map((_, i) => i);
    order.splice(to, 0, ...order.splice(from, 1));
    this.#follow(list, order, () => true);
    this.#reindex(list, order);
    this.#commit(next);
  }

  /**
   * Makes the selection follow its entry to where it went in a list, or go
   * back to the definition if the entry is gone.
   *
   * Args:
   *   list: The list that changes.
   *   order: See `#reindex`.
   *   survives: Whether the entry that was at an index is still there.
   */
  #follow(
    list: string,
    order: (number | null)[],
    survives: (was: number) => boolean,
  ): void {
    const match = /^([^.[\]]+)\[(\d+)\]$/.exec(this.selected);
    if (match === null || match[1] !== list) return;
    const was = Number(match[2]);
    const now = survives(was) ? order.indexOf(was) : -1;
    this.selected = now < 0 ? "" : `${list}[${now}]`;
  }

  /**
   * Moves the sentences and the problems of a list's entries to where the
   * entries went, so that they stay beside them until the server says again.
   *
   * Args:
   *   list: The list that changed.
   *   order: For each place in the new list, where its entry was before; null
   *     for a new entry, which is incomplete until the server says otherwise.
   */
  #reindex(list: string, order: (number | null)[]): void {
    const kind: Kind = this.ref.kind;
    const sentences: Record<string, string | null> = {};
    for (const [path, sentence] of Object.entries(this.sentences)) {
      if (entryOfField(kind, path)?.list !== list) sentences[path] = sentence;
    }
    const problems = this.problems.filter(
      (problem) => entryOfField(kind, problem.field)?.list !== list,
    );
    order.forEach((was, now) => {
      sentences[`${list}[${now}]`] =
        was === null ? null : (this.sentences[`${list}[${was}]`] ?? null);
      if (was === null) return;
      for (const problem of this.problems) {
        const entry = entryOfField(kind, problem.field);
        if (entry?.list === list && entry.index === was) {
          problems.push({
            ...problem,
            field: `${list}[${now}]${entry.rest ? `.${entry.rest}` : ""}`,
          });
        }
      }
    });
    this.sentences = sentences;
    this.problems = problems;
  }

  // ---- Problems --------------------------------------------------------

  /**
   * The messages of the problems at and under a path, by their path relative
   * to it, as a form takes them.
   *
   * Args:
   *   prefix: The path of what the form edits; empty for the whole document.
   */
  problemsFor(prefix: string): Record<string, string[]> {
    const found: Record<string, string[]> = {};
    for (const { field, message } of this.problems) {
      let relative: string | null = null;
      if (prefix === "") relative = field;
      else if (field === prefix) relative = "";
      else if (field.startsWith(`${prefix}.`)) {
        relative = field.slice(prefix.length + 1);
      }
      if (relative !== null) (found[relative] ??= []).push(message);
    }
    return found;
  }

  /** The messages of the problems at an entry or under it. */
  problemsOfEntry(path: string): string[] {
    return this.problems
      .filter(
        ({ field }) =>
          field === path ||
          field.startsWith(`${path}.`) ||
          field.startsWith(`${path}[`),
      )
      .map(({ message }) => message);
  }

  /**
   * Selects what a problem is about and asks Properties to focus its field.
   *
   * Args:
   *   field: The field as the problem gives it (`effects[0].effect.power`).
   */
  reveal(field: string): void {
    const entry = entryOfField(this.ref.kind, field);
    this.selected = entry === null ? "" : entry.path;
    this.showJson = false;
    // A file that cannot be edited has no form to focus a field of.
    this.focusRequest =
      this.phase === "unreadable"
        ? null
        : { field: entry === null ? field : entry.rest };
    this.#clampSelected();
  }
}

/**
 * The editors of the open tabs. An editor is made when its tab opens and
 * lives until the tab closes, so the undo history survives a switch of tab.
 */
export class EditorSet {
  readonly #editors = new SvelteMap<string, EditorState>();

  /** The editor of a tab, if it has one. */
  get(ref: TabRef): EditorState | undefined {
    return this.#editors.get(tabKey(ref));
  }

  /**
   * The editor of a tab, made if it has none; undefined for a tab that is
   * not of a kind of content (a stale tab restored from the browser).
   */
  ensure(ref: TabRef): EditorState | undefined {
    if (!isKind(ref.kind)) return undefined;
    const key = tabKey(ref);
    let editor = this.#editors.get(key);
    if (editor === undefined) {
      editor = new EditorState({ kind: ref.kind, id: ref.id });
      this.#editors.set(key, editor);
    }
    return editor;
  }

  /** Makes the editors of the tabs that have none and closes those of tabs that are gone. */
  sync(tabs: readonly TabRef[]): void {
    const open = tabs.map(tabKey);
    for (const [key, editor] of [...this.#editors]) {
      if (!open.includes(key)) {
        void editor.dispose();
        this.#editors.delete(key);
      }
    }
    for (const tab of tabs) this.ensure(tab);
  }

  /** Whether any editor has edits that nothing will save by itself; see `EditorState.stuck`. */
  get hasStuck(): boolean {
    return this.stuck.length > 0;
  }

  /** The editors whose edits nothing will save by itself; see `EditorState.stuck`. */
  get stuck(): EditorState[] {
    return [...this.#editors.values()].filter((editor) => editor.stuck);
  }

  /** Saves what every editor has pending, trying again the saves that failed. */
  async flushAll(): Promise<void> {
    await Promise.all([...this.#editors.values()].map((e) => e.flush()));
  }

  /** Tells every editor the revision of the project. */
  onRevision(revision: number): void {
    for (const editor of this.#editors.values())
      void editor.onRevision(revision);
  }

  /** Saves what every editor has pending and closes them. */
  async disposeAll(): Promise<void> {
    const editors = [...this.#editors.values()];
    this.#editors.clear();
    await Promise.all(editors.map((editor) => editor.dispose()));
  }
}
