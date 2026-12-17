import { api, ApiError, asApiError, unwrap } from "../api/client";
import type { components } from "../api/schema";

export type ProjectSummary = components["schemas"]["ProjectSummary"];
export type LibraryEntry = components["schemas"]["Entry"];
export type Problem = components["schemas"]["Problem"];
export type ProjectList = components["schemas"]["ProjectList"];

/**
 * What the app is showing: `loading` while it asks the server whether a
 * project is open, `picker` when none is, `workspace` when one is, `failed`
 * when the server could not be asked.
 */
export type Phase = "loading" | "picker" | "workspace" | "failed";

/** The project the studio has open, and the library of its contents. */
class ProjectState {
  phase: Phase = $state("loading");
  /** The open project; null unless `phase` is `workspace`. */
  summary: ProjectSummary | null = $state(null);
  /** Every content file of the open project. */
  library: LibraryEntry[] = $state([]);
  /** Why the library could not be loaded; null when it could. */
  libraryError: ApiError | null = $state(null);
  /** Whether the library has been loaded since the project was entered. */
  libraryLoaded = $state(false);
  /**
   * Whether a revision is known that the library has not been loaded for
   * yet: what it lists may be older than the files. Cleared when the library
   * loads.
   */
  libraryBehind = $state(false);
  /** Every problem of every file of the open project. */
  problems: Problem[] = $state([]);
  /** Why the problems could not be loaded; null when they could. */
  problemsError: ApiError | null = $state(null);
  /** Why the start-up check failed; set when `phase` is `failed`. */
  startError: ApiError | null = $state(null);
  /**
   * The project the server turned out to have forgotten (it restarted), kept
   * so the picker can offer to reopen it; null otherwise.
   */
  forgotten: { name: string; path: string } | null = $state(null);

  /** Asks the server for the open project, and picks the first screen. */
  async start(): Promise<void> {
    this.phase = "loading";
    this.startError = null;
    try {
      this.enter(await unwrap(api.GET("/api/project")));
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        this.phase = "picker";
      } else {
        this.startError = asApiError(error);
        this.phase = "failed";
      }
    }
  }

  /** Shows the workspace of a project the server has just opened. */
  enter(summary: ProjectSummary): void {
    this.forgotten = null;
    this.summary = summary;
    this.#forget();
    this.phase = "workspace";
    void this.refreshLibrary();
    void this.refreshProblems();
  }

  /** Creates an empty project in the projects folder and opens it. */
  async create(name: string): Promise<void> {
    this.enter(await unwrap(api.POST("/api/projects", { body: { name } })));
  }

  /** Copies the example project into the projects folder and opens it. */
  async copyExample(name: string): Promise<void> {
    this.enter(
      await unwrap(api.POST("/api/projects/example", { body: { name } })),
    );
  }

  /** Opens the project in a folder, replacing the one the server had open. */
  async openFolder(path: string): Promise<void> {
    this.enter(await unwrap(api.POST("/api/project/open", { body: { path } })));
  }

  /**
   * Goes back to the project picker. Only the page forgets the project: the
   * server keeps it open until another one is opened.
   */
  close(): void {
    this.forgotten = null;
    this.summary = null;
    this.#forget();
    this.phase = "picker";
  }

  /**
   * Goes back to the project picker because the server says no project is
   * open, as after a restart. The project is remembered in `forgotten`, so
   * that the picker can offer to reopen it; nothing is reopened here.
   */
  serverForgotProject(): void {
    const known = this.summary;
    this.close();
    if (known) this.forgotten = { name: known.name, path: known.path };
  }

  #forget(): void {
    this.library = [];
    this.libraryError = null;
    this.libraryLoaded = false;
    this.libraryBehind = false;
    this.problems = [];
    this.problemsError = null;
  }

  /**
   * Loads the library again. An answer that arrives after another project
   * was opened, or after a later call, is dropped. A failed load keeps the
   * library it had and sets `libraryError`.
   *
   * Returns:
   *   Whether the answer was applied.
   */
  async refreshLibrary(): Promise<boolean> {
    const path = this.summary?.path;
    if (path === undefined) return false;
    const call = ++this.#libraryCall;
    const current = () =>
      call === this.#libraryCall && this.summary?.path === path;
    try {
      const entries = await unwrap(api.GET("/api/library"));
      if (!current()) return false;
      this.library = entries;
      this.libraryLoaded = true;
      this.libraryBehind = false;
      this.libraryError = null;
      return true;
    } catch (error) {
      if (current()) this.libraryError = asApiError(error);
      return false;
    }
  }

  /** Loads the problems again, with the same rules as `refreshLibrary`. */
  async refreshProblems(): Promise<boolean> {
    const path = this.summary?.path;
    if (path === undefined) return false;
    const call = ++this.#problemsCall;
    const current = () =>
      call === this.#problemsCall && this.summary?.path === path;
    try {
      const problems = await unwrap(api.GET("/api/problems"));
      if (!current()) return false;
      this.problems = problems;
      this.problemsError = null;
      return true;
    } catch (error) {
      if (current()) this.problemsError = asApiError(error);
      return false;
    }
  }

  /**
   * Takes in a new revision of the open project, whether the watcher saw it
   * or the studio made it by saving: the library and the problems are loaded
   * again. The revision is recorded first, so that the watcher does not
   * announce a change the studio knows about; it never goes back. Until the
   * library has been loaded for it, `libraryBehind` is true.
   *
   * Returns:
   *   Whether the library and the problems were both loaded and applied.
   */
  async sync(revision: number): Promise<boolean> {
    const known = this.summary;
    if (known === null) return false;
    if (revision > known.revision) {
      this.summary = { ...known, revision };
      this.libraryBehind = true;
    }
    const [library, problems] = await Promise.all([
      this.refreshLibrary(),
      this.refreshProblems(),
    ]);
    return library && problems;
  }

  /**
   * Saves the project's name, seed and team colours over its `project.json`.
   * The summary the server answers with replaces the one the page has, so
   * the board's rings and the top bar change at once.
   *
   * Throws:
   *   ApiError: If the server refuses or cannot be reached.
   */
  async saveSettings(settings: {
    name: string;
    seed: number;
    team_colours: ProjectSummary["team_colours"];
  }): Promise<void> {
    const known = this.summary;
    if (known === null) {
      throw new ApiError(0, { message: "No project is open." });
    }
    const saved = await unwrap(
      api.PUT("/api/project/settings", {
        body: { project: known.path, ...settings },
      }),
    );
    const current = this.summary;
    if (current?.path !== saved.path) return;
    this.summary = {
      ...saved,
      revision: Math.max(saved.revision, current.revision),
    };
  }

  #libraryCall = 0;
  #problemsCall = 0;
}

export const project = new ProjectState();

/** Display name of a library entry: its `name`, else its id. */
export function displayName(entry: Pick<LibraryEntry, "name" | "id">): string {
  return entry.name ?? entry.id;
}
