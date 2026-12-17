import { api, asApiError, unwrap, type ApiError } from "../api/client";
import type { components } from "../api/schema";
import type { PresentationFile } from "../content/types";
import {
  badgeFor,
  tokenFor,
  zoneFor,
  type ResolvedBadge,
  type ResolvedToken,
  type ResolvedZone,
  type TokenModel,
} from "./look";

type Problem = components["schemas"]["Problem"];

const EMPTY: PresentationFile = { format: 1 };

/**
 * The open project's `presentation.json` and the names of its images, and
 * the looks resolved from them.
 *
 * `follow` keeps it in step with the project: the workspace calls it with the
 * project's path and revision whenever either changes.
 */
class PresentationState {
  /** The file as the server read it: the entries that validate. */
  file: PresentationFile = $state(EMPTY);
  /** Names this version of the file's text; a save says which one it started from. */
  hash: string | null = $state(null);
  /** The problems of the file, each with the path of its entry in `field`. */
  problems: Problem[] = $state([]);
  /** The names of the project's images. */
  images: string[] = $state([]);
  /** Whether the file has been loaded since the project was entered. */
  loaded = $state(false);
  /** Why the last load failed; null when it did not. */
  error: ApiError | null = $state(null);

  #path: string | null = null;
  #revision = -1;
  #call = 0;

  /**
   * Loads the presentation and the images of a project at a revision, unless
   * they are the ones already loaded. Another project's data is forgotten at
   * once; a failed load keeps what the project had and sets `error`; an
   * answer that a later call overtook is dropped.
   */
  async follow(path: string, revision: number): Promise<void> {
    if (path === this.#path && revision === this.#revision) return;
    if (path !== this.#path) this.forget();
    this.#path = path;
    this.#revision = revision;
    const call = ++this.#call;
    try {
      const [view, assets] = await Promise.all([
        unwrap(api.GET("/api/presentation")),
        unwrap(api.GET("/api/assets")),
      ]);
      if (call !== this.#call) return;
      // The server leaves out what does not validate, so `data` has the shape.
      this.file = view.data as unknown as PresentationFile;
      this.hash = view.hash;
      this.problems = view.problems;
      this.images = assets.map((asset) => asset.name);
      this.loaded = true;
      this.error = null;
    } catch (error) {
      if (call === this.#call) this.error = asApiError(error);
    }
  }

  /** Forgets everything; the next `follow` loads from scratch. */
  forget(): void {
    this.#call++;
    this.#path = null;
    this.#revision = -1;
    this.file = EMPTY;
    this.hash = null;
    this.problems = [];
    this.images = [];
    this.loaded = false;
    this.error = null;
  }

  /** The look of a unit on the board; see `tokenFor` in `look.ts`. */
  tokenFor(
    scenario: string | null,
    unit: { id: string; model: string | null; name: string },
    models: readonly TokenModel[],
  ): ResolvedToken {
    return tokenFor(this.file, scenario, unit, models, this.images);
  }

  /** The look of a status or an element; see `badgeFor` in `look.ts`. */
  badgeFor(
    kind: "statuses" | "elements",
    id: string,
    name: string,
  ): ResolvedBadge {
    return badgeFor(kind, id, name, this.file);
  }

  /** The look of a zone; see `zoneFor` in `look.ts`. */
  zoneFor(id: string): ResolvedZone {
    return zoneFor(id, this.file);
  }
}

export const presentation = new PresentationState();
