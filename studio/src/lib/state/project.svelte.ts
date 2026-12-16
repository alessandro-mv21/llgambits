import { api, ApiError, asApiError, unwrap } from "../api/client";
import type { components } from "../api/schema";

export type ProjectSummary = components["schemas"]["ProjectSummary"];
export type LibraryEntry = components["schemas"]["Entry"];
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
  /** Why the start-up check failed; set when `phase` is `failed`. */
  startError: ApiError | null = $state(null);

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
    this.summary = summary;
    this.library = [];
    this.libraryError = null;
    this.phase = "workspace";
    void this.refreshLibrary();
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
    this.summary = null;
    this.library = [];
    this.libraryError = null;
    this.phase = "picker";
  }

  /**
   * Loads the library again. An answer that arrives after another project
   * was opened, or after a later call, is dropped. A failed load keeps the
   * library it had and sets `libraryError`.
   */
  async refreshLibrary(): Promise<void> {
    const path = this.summary?.path;
    if (path === undefined) return;
    const call = ++this.#libraryCall;
    try {
      const entries = await unwrap(api.GET("/api/library"));
      if (call !== this.#libraryCall || this.summary?.path !== path) return;
      this.library = entries;
      this.libraryError = null;
    } catch (error) {
      if (call !== this.#libraryCall || this.summary?.path !== path) return;
      this.libraryError = asApiError(error);
    }
  }

  #libraryCall = 0;
}

export const project = new ProjectState();

/** Display name of a library entry: its `name`, else its id. */
export function displayName(entry: Pick<LibraryEntry, "name" | "id">): string {
  return entry.name ?? entry.id;
}
