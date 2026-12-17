import { SvelteMap } from "svelte/reactivity";
import { api, unwrap } from "../api/client";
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
import type { ContentView } from "../library/content.svelte";
import type { UnitViews } from "../scenario/scene.svelte";
import { project, type Problem } from "../state/project.svelte";
import {
  isDefinition,
  PRESENTATION,
  tabKey,
  type Tab,
  type TabRef,
} from "../state/tabs.svelte";
import {
  isDoc,
  SavedDocument,
  type Doc,
  type DocumentOptions,
  type Phase,
  type WriteRequest,
} from "./document.svelte";
import { entryOfField, LAYOUTS, type EntryListLayout } from "./layouts";
import { PresentationEditor } from "../presentation/presentationEditor.svelte";

export { isDoc, type Doc, type Phase };

/** What is wrong with a field, as the server says it. */
export type FieldProblem = Pick<Problem, "field" | "message">;

export type EditorOptions = DocumentOptions;

/**
 * One definition being edited.
 *
 * On top of what every edited file has (see `SavedDocument`) it holds which
 * entry is selected, and what the server last said of the document: the
 * sentences of the entries, the problems, the summary. The server's answer to
 * a save is what refreshes them.
 *
 * Every change to the document goes through `edit`, `editAt` or one of the
 * entry operations, each of which is one step of the history (typing in one
 * field is a single step). Library operations (rename, delete) are not part of
 * it.
 */
export class EditorState extends SavedDocument<ContentView> {
  readonly ref: { kind: Kind; id: string };

  /** The file's text; set only when it is not a JSON object, to show it. */
  text: string | null = $state(null);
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

  #unitsCall = 0;
  #unitsAsked: { revision: number | undefined } | null = null;

  constructor(ref: { kind: Kind; id: string }, options: EditorOptions = {}) {
    super(options);
    this.ref = { kind: ref.kind, id: ref.id };
    void this.reload();
  }

  /** The lists of the definition that the centre shows entry by entry. */
  get lists(): readonly EntryListLayout[] {
    return LAYOUTS[this.ref.kind].lists;
  }

  /** The schema of this kind of content. */
  get schema(): JsonSchema {
    return kindSchemas[this.ref.kind];
  }

  protected fetch(): Promise<ContentView> {
    return unwrap(
      api.GET("/api/content/{kind}/{content_id}", {
        params: { path: { kind: this.ref.kind, content_id: this.ref.id } },
      }),
    );
  }

  protected write(value: Doc, request: WriteRequest) {
    return unwrap(
      api.PUT("/api/content/{kind}/{content_id}", {
        params: { path: { kind: this.ref.kind, content_id: this.ref.id } },
        body: {
          project: request.project,
          base_hash: request.baseHash,
          data: value,
          force: request.force,
        },
        keepalive: request.keepalive,
      }),
    );
  }

  protected adopt(view: ContentView): void {
    this.path = view.path;
    this.derive(view);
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
  protected derive(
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

  protected restored(): void {
    this.#clampSelected();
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
    this.commit(set(this.data, [list], [...items, blank(node)]));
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
    this.commit(set(this.data, [list], items.toSpliced(index + 1, 0, copy)));
  }

  /** Takes an entry out of its list; if it was selected, the definition is. */
  deleteEntry(list: string, index: number): void {
    const items = this.entries(list);
    if (this.data === null || index >= items.length) return;
    const order: (number | null)[] = items.map((_, i) => i);
    order.splice(index, 1);
    this.#follow(list, order, (was) => was !== index);
    this.#reindex(list, order);
    this.commit(remove(this.data, [list, index]));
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
    this.commit(next);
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

/** An editor of a tab: of a definition, or of the presentation. */
export type TabEditor = EditorState | PresentationEditor;

/**
 * The editors of the open tabs. An editor is made when its tab opens and
 * lives until the tab closes, so the undo history survives a switch of tab.
 */
export class EditorSet {
  readonly #editors = new SvelteMap<string, EditorState>();
  #presentation: PresentationEditor | null = $state.raw(null);

  /** The editor of a definition's tab, if it has one. */
  get(ref: TabRef): EditorState | undefined {
    return this.#editors.get(tabKey(ref));
  }

  /** The editor of the presentation, while its tab is open. */
  get presentation(): PresentationEditor | null {
    return this.#presentation;
  }

  /** The editor of any tab, if it has one. */
  of(tab: Tab): TabEditor | undefined {
    return isDefinition(tab)
      ? this.get(tab)
      : (this.#presentation ?? undefined);
  }

  /**
   * The editor of a definition's tab, made if it has none; undefined for a
   * tab that is not of a kind of content (a stale tab restored from the
   * browser).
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

  /** The editor of the presentation, made if it has none. */
  ensurePresentation(): PresentationEditor {
    this.#presentation ??= new PresentationEditor();
    return this.#presentation;
  }

  /** Makes the editors of the tabs that have none and closes those of tabs that are gone. */
  sync(tabs: readonly Tab[]): void {
    const open = tabs.map(tabKey);
    for (const [key, editor] of [...this.#editors]) {
      if (!open.includes(key)) {
        void editor.dispose();
        this.#editors.delete(key);
      }
    }
    if (this.#presentation && !open.includes(tabKey(PRESENTATION))) {
      void this.#presentation.dispose();
      this.#presentation = null;
    }
    for (const tab of tabs) {
      if (isDefinition(tab)) this.ensure(tab);
      else this.ensurePresentation();
    }
  }

  get #all(): TabEditor[] {
    return [
      ...this.#editors.values(),
      ...(this.#presentation ? [this.#presentation] : []),
    ];
  }

  /** Whether any editor has edits that nothing will save by itself; see `SavedDocument.stuck`. */
  get hasStuck(): boolean {
    return this.stuck.length > 0;
  }

  /** The editors whose edits nothing will save by itself; see `SavedDocument.stuck`. */
  get stuck(): TabEditor[] {
    return this.#all.filter((editor) => editor.stuck);
  }

  /** Saves what every editor has pending, trying again the saves that failed. */
  async flushAll(): Promise<void> {
    await Promise.all(this.#all.map((e) => e.flush()));
  }

  /** Tells every editor the revision of the project. */
  onRevision(revision: number): void {
    for (const editor of this.#all) void editor.onRevision(revision);
  }

  /** Saves what every editor has pending and closes them. */
  async disposeAll(): Promise<void> {
    const editors = this.#all;
    this.#editors.clear();
    this.#presentation = null;
    await Promise.all(editors.map((editor) => editor.dispose()));
  }
}
