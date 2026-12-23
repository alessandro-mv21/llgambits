import { api, ApiError, unwrap } from "../api/client";
import type { components } from "../api/schema";
import type { EditorSet } from "../editor/editor.svelte";
import { kindLabel, type Kind } from "../kinds";
import { displayName, project } from "../state/project.svelte";
import { selection } from "../state/selection.svelte";
import {
  isDefinition,
  PRESENTATION,
  tabKey,
  type Tab,
  type TabRef,
  type TabsState,
} from "../state/tabs.svelte";
import { MAX_ID_LENGTH, NUMBER_ROOM, shapeProblem } from "./ids";

export type SavedContent = components["schemas"]["SavedContent"];
export type RenamePlan = components["schemas"]["RenameResult"];
export type Deleted = components["schemas"]["Deleted"];
export type TrashEntry = components["schemas"]["TrashEntry"];

// ---- Ids -----------------------------------------------------------------

/**
 * The id the server gives a new content named `name` (`new_id` in
 * `src/studio/templates.py`), so that the New dialog can show it before the
 * server is asked: lowercase, accents dropped, every run of characters other
 * than letters and digits one underscore with none at the ends, a long one
 * cut to leave room for the number, `content` when nothing is left, and `_2`,
 * `_3`... added while the id is taken. The
 * server stays the authority; `operations.test.ts` runs the cases of its own
 * tests through this.
 */
export function suggestId(name: string, taken: Iterable<string>): string {
  const ascii = name.normalize("NFKD").replace(/\P{ASCII}/gu, "");
  const base =
    ascii
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "_")
      .slice(0, MAX_ID_LENGTH - NUMBER_ROOM)
      .replace(/^_+|_+$/g, "") || "content";
  const used = [...taken];
  let candidate = base;
  for (let number = 2; used.includes(candidate); number += 1) {
    candidate = `${base}_${number}`;
  }
  return candidate;
}

/**
 * Why a text cannot be the id of a new or renamed content of a kind, in
 * words; null when it can. The rule of the engine: lowercase letters, digits
 * and underscores, and the server's: at most 64 of them.
 *
 * Args:
 *   id: The text.
 *   kind: The kind of content.
 *   taken: The ids of that kind that exist.
 */
export function idProblem(
  id: string,
  kind: Kind,
  taken: Iterable<string>,
): string | null {
  if (id === "") return "Give it an id.";
  const shape = shapeProblem(id);
  if (shape !== null) return shape;
  for (const other of taken) {
    if (other === id)
      return `A ${kindLabel(kind)} with this id exists already.`;
  }
  return null;
}

/** The ids of a kind that the library has. */
export function idsOf(kind: Kind): string[] {
  return project.library.filter((e) => e.kind === kind).map((e) => e.id);
}

// ---- Calls ---------------------------------------------------------------

function openProject(): string {
  const path = project.summary?.path;
  if (path === undefined) {
    throw new ApiError(0, { message: "No project is open." });
  }
  return path;
}

/**
 * Creates a definition from the template of its kind.
 *
 * Every call that changes the project hands its revision to `project.sync`,
 * so that the change watcher does not announce what the studio did itself;
 * the library and the problems load again meanwhile.
 *
 * Args:
 *   kind: The kind of content.
 *   name: Its name.
 *   id: Its id.
 */
export async function createContent(
  kind: Kind,
  name: string,
  id: string,
): Promise<SavedContent> {
  const view = await unwrap(
    api.POST("/api/content/{kind}", {
      params: { path: { kind } },
      body: { project: openProject(), name, id },
    }),
  );
  void project.sync(view.revision);
  return view;
}

/** Copies a definition under a new id and answers with the copy. */
export async function duplicateContent(ref: TabRef): Promise<SavedContent> {
  const view = await unwrap(
    api.POST("/api/content/{kind}/{content_id}/duplicate", {
      params: { path: { kind: ref.kind, content_id: ref.id } },
      body: { project: openProject() },
    }),
  );
  void project.sync(view.revision);
  return view;
}

/**
 * The tabs of the files a rename changes: a definition has one each, and the
 * presentation has its own when the rename changes it.
 */
export function renamedTabs(
  plan: Pick<RenamePlan, "files" | "presentation">,
): Tab[] {
  const tabs: Tab[] = plan.files.map(({ kind, id }) => ({ kind, id }));
  return plan.presentation ? [...tabs, PRESENTATION] : tabs;
}

/**
 * Lists (`apply` false) or does (`apply` true) the rename of a definition and
 * of the references to it.
 */
export async function renameContent(
  ref: TabRef,
  newId: string,
  apply: boolean,
): Promise<RenamePlan> {
  const plan = await unwrap(
    api.POST("/api/content/{kind}/{content_id}/rename", {
      params: { path: { kind: ref.kind, content_id: ref.id } },
      body: { project: openProject(), new_id: newId, apply },
    }),
  );
  if (apply) void project.sync(plan.revision);
  return plan;
}

/**
 * Moves a definition to the trash. Refused (409) when other contents use it;
 * `usersOf` reads who.
 */
export async function deleteContent(ref: TabRef): Promise<Deleted> {
  const deleted = await unwrap(
    api.DELETE("/api/content/{kind}/{content_id}", {
      params: { path: { kind: ref.kind, content_id: ref.id } },
      body: { project: openProject() },
    }),
  );
  void project.sync(deleted.revision);
  return deleted;
}

/** The users a refused delete names in its `details`, one `kind/id` a line. */
export function usersOf(error: ApiError): TabRef[] {
  return (error.details ?? "")
    .split("\n")
    .map((line) => line.split("/"))
    .filter((parts) => parts.length === 2 && parts[0] !== "" && parts[1] !== "")
    .map(([kind, id]) => ({ kind, id }));
}

/** The deleted definitions, newest first. */
export function listTrash(): Promise<TrashEntry[]> {
  return unwrap(api.GET("/api/trash"));
}

/** Moves a deleted definition back; refused (409) when its id is taken. */
export async function restoreEntry(entry: string): Promise<SavedContent> {
  const view = await unwrap(
    api.POST("/api/trash/{entry}/restore", {
      params: { path: { entry } },
      body: { project: openProject() },
    }),
  );
  void project.sync(view.revision);
  return view;
}

// ---- Orchestration -------------------------------------------------------

/**
 * Ends a message with a period, unless it ends in punctuation already, as a
 * name may (`Spark Bolt!`).
 */
function sentence(text: string): string {
  return /[.!?]$/.test(text) ? text : `${text}.`;
}

/** The dialog the library operations have open. */
export type OperationDialog =
  | { type: "new"; kind: Kind }
  | { type: "rename"; ref: TabRef }
  | { type: "delete"; ref: TabRef };

/** What the last operation tells the designer. */
export interface OperationMessage {
  tone: "info" | "positive" | "danger";
  text: string;
  /** A button of the message, such as Undo. */
  action?: { label: string; run: () => void };
}

/**
 * The library operations of the open project as the workspace sees them:
 * which dialog is open, what the last operation said, and what each one
 * does to the tabs, the editors and the selection.
 *
 * The dialogs do the calls (they have errors to show); this does what comes
 * after. Library operations are not steps of an editor's undo history. A
 * renamed definition keeps its tab, but its editor starts again under the new
 * id, so its history is gone; so is the history of the editors of the files
 * whose references the rename rewrites, which load them again. A deleted
 * definition loses its tab, and restoring it does not bring the tab back.
 */
export class LibraryOperations {
  dialog: OperationDialog | null = $state(null);
  message: OperationMessage | null = $state(null);

  readonly #tabs: TabsState;
  readonly #editors: EditorSet;

  constructor(tabs: TabsState, editors: EditorSet) {
    this.#tabs = tabs;
    this.#editors = editors;
  }

  newContent(kind: Kind): void {
    this.dialog = { type: "new", kind };
  }

  rename(ref: TabRef): void {
    this.dialog = { type: "rename", ref: { kind: ref.kind, id: ref.id } };
  }

  remove(ref: TabRef): void {
    this.dialog = { type: "delete", ref: { kind: ref.kind, id: ref.id } };
  }

  closeDialog(): void {
    this.dialog = null;
  }

  dismiss(): void {
    this.message = null;
  }

  /**
   * Saves what the open editors of some definitions have pending, so that an
   * operation sees the files as the designer sees them (and a rename or a
   * delete is not followed by a save to the old id or over the rewritten
   * file).
   *
   * Args:
   *   tabs: The tabs of the files; those with no open editor are skipped.
   *
   * Throws:
   *   Error: If something stays unsaved; the message names the editors and
   *     says what to do.
   */
  async flush(tabs: Tab[]): Promise<void> {
    const open = tabs.flatMap((tab) => this.#editors.of(tab) ?? []);
    await Promise.all(open.map((editor) => editor.flush()));
    const stuck = open.filter((editor) => !editor.saved);
    if (stuck.length === 0) return;
    const which = stuck.map(
      (editor) =>
        `${this.#name(editor.ref)} (${editor.saveError ?? "it is still saving"})`,
    );
    throw new Error(
      `${
        stuck.length === 1 ? "The open editor of" : "The open editors of"
      } ${which.join(", ")} ${stuck.length === 1 ? "has" : "have"} changes that are not saved. Settle that first.`,
    );
  }

  /** Opens the editor of a definition that was just made. */
  created(ref: TabRef): void {
    this.dialog = null;
    this.#tabs.open(ref);
    selection.set(ref);
  }

  /** Copies a definition and opens the copy. */
  async duplicate(ref: TabRef): Promise<void> {
    try {
      await this.flush([ref]);
      const copy = await duplicateContent(ref);
      this.created({ kind: copy.kind, id: copy.id });
    } catch (error) {
      this.#fail(error);
    }
  }

  /**
   * Renames a definition and updates the references to it, the way the check
   * listed them. The open editors of the definition and of the files that
   * change (the presentation's too, which holds the look of the definition)
   * are saved first, and refuse the rename if they cannot be (a save after
   * the rewrite would write the old id back). The editors of the files that
   * change then load them again with a new history: the rewrite is not an
   * edit to undo.
   *
   * Args:
   *   ref: The definition.
   *   newId: Its new id.
   *   files: The tabs of the files the check listed as changing (see
   *     `renamedTabs`).
   *
   * Throws:
   *   Error: If an editor cannot be saved, or the server refuses.
   */
  async applyRename(ref: TabRef, newId: string, files: Tab[]): Promise<void> {
    await this.flush([ref, ...files]);
    const rewriting = files.flatMap((file) => this.#editors.of(file) ?? []);
    for (const editor of rewriting) editor.expectRewrite();
    let applied: RenamePlan;
    try {
      applied = await renameContent(ref, newId, true);
    } catch (error) {
      for (const editor of rewriting) editor.cancelRewrite();
      throw error;
    }
    const rewritten = renamedTabs(applied).map(tabKey);
    for (const editor of rewriting) {
      if (!rewritten.includes(editor.key)) editor.cancelRewrite();
    }
    this.#renamed(ref, newId);
  }

  /** The tab of a renamed definition follows the new id. */
  #renamed(ref: TabRef, newId: string): void {
    this.dialog = null;
    this.#tabs.rename(ref, newId);
    if (selection.current && tabKey(selection.current) === tabKey(ref)) {
      selection.set({ kind: ref.kind, id: newId });
    }
    this.message = {
      tone: "positive",
      text: `Renamed ${this.#name(ref)} to ${newId}.`,
    };
  }

  /** The tab of a deleted definition closes; the message offers to undo. */
  deleted(ref: TabRef, entry: string): void {
    this.dialog = null;
    const name = this.#name(ref);
    this.#tabs.close(ref);
    if (selection.current && tabKey(selection.current) === tabKey(ref)) {
      selection.set(null);
    }
    this.message = {
      tone: "info",
      text: `Moved ${kindLabel(ref.kind)} ${name} to the trash.`,
      action: { label: "Undo", run: () => void this.restore(entry, name) },
    };
  }

  /** Moves a deleted definition back from the trash. */
  async restore(entry: string, name: string): Promise<boolean> {
    try {
      const view = await restoreEntry(entry);
      this.message = {
        tone: "positive",
        text: sentence(`Restored ${kindLabel(view.kind)} ${name}`),
      };
      return true;
    } catch (error) {
      this.#fail(error);
      return false;
    }
  }

  #name(tab: Tab): string {
    if (!isDefinition(tab)) return "the presentation";
    const entry = project.library.find((e) => tabKey(e) === tabKey(tab));
    return entry ? displayName(entry) : tab.id;
  }

  #fail(error: unknown): void {
    this.message = {
      tone: "danger",
      text: error instanceof Error ? error.message : String(error),
    };
  }
}
