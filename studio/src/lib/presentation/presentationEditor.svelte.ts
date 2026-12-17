import { api, unwrap } from "../api/client";
import type { components } from "../api/schema";
import type { PresentationFile } from "../content/types";
import {
  SavedDocument,
  type Doc,
  type DocumentOptions,
  type Phase,
  type WriteRequest,
} from "../editor/document.svelte";
import { PRESENTATION } from "../state/tabs.svelte";
import { removeLook, setLookField, type LookAddress } from "./rows";

export type PresentationView = components["schemas"]["PresentationView"];
type Problem = components["schemas"]["Problem"];

/** A unit of a scenario, as far as its row goes. */
export interface ScenarioUnit {
  id: string;
  name: string;
  /** Id of its unit model; null for a unit written in full. */
  model: string | null;
}

/**
 * `presentation.json` being edited in its tab.
 *
 * It saves and undoes like a definition does (see `SavedDocument`). Every
 * change goes through `setField` or `remove`, which keep the document to the
 * fields the designer set. What the server read of the file is what is
 * shown: an entry that did not validate is left out, with its problem listed
 * in `problems`, and the next save writes the file without it.
 */
export class PresentationEditor extends SavedDocument<PresentationView> {
  readonly ref = PRESENTATION;

  /** The problems of the file as the server last read it, each with the path of its entry. */
  problems: readonly Problem[] = $state.raw([]);
  /**
   * The units of each scenario of the library, by scenario id; null for a
   * scenario whose units could not be read. A scenario not yet asked for is
   * missing.
   */
  scenarioUnits: Readonly<Record<string, readonly ScenarioUnit[] | null>> =
    $state.raw({});
  /**
   * Whether the tab refuses edits: the file as it was loaded has problems, so
   * what the server could not read is missing from the document, and the next
   * save would leave it out for good. `editAnyway` lifts it. The file read
   * again (from disk, or by "Load the file") sets it afresh; the problems a
   * save of the designer's own makes do not.
   */
  readOnly = $state(false);
  /** The look whose row the tab is to show; the tab takes it. */
  focusRequest: LookAddress | null = $state(null);

  phase: Phase = $derived(
    this.data !== null
      ? "ready"
      : this.loadError !== null
        ? "failed"
        : "loading",
  );

  /** The document, as the board's looks read it. */
  get file(): PresentationFile {
    return (this.data ?? { format: 1 }) as unknown as PresentationFile;
  }

  #unitsCall = 0;
  #unitsAsked: string | null = null;

  constructor(options: DocumentOptions = {}) {
    super(options);
    void this.reload();
  }

  protected fetch(): Promise<PresentationView> {
    return unwrap(api.GET("/api/presentation"));
  }

  protected write(value: Doc, request: WriteRequest) {
    return unwrap(
      api.PUT("/api/presentation", {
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

  protected adopt(view: PresentationView): void {
    this.data = view.data;
    this.readOnly = view.problems.length > 0;
    this.derive(view);
  }

  protected commit(next: Doc, group?: string, window?: number): void {
    if (this.readOnly) return;
    super.commit(next, group, window);
  }

  // A history from before the file was read again must not write over it either.
  undo(): void {
    if (!this.readOnly) super.undo();
  }

  redo(): void {
    if (!this.readOnly) super.redo();
  }

  /** The designer chose to edit what could be read, and to lose the rest at the next save. */
  editAnyway(): void {
    this.readOnly = false;
  }

  protected derive(view: PresentationView): void {
    this.problems = view.problems;
  }

  /**
   * Sets one field of a look, or sends it back to the default (undefined).
   * Typing in one field is one undo step.
   */
  setField(
    address: LookAddress,
    field: string,
    value: string | undefined,
  ): void {
    if (this.data === null) return;
    this.edit(setLookField(this.data, address, field, value));
  }

  /** Takes a look out of the file. */
  remove(address: LookAddress): void {
    if (this.data === null) return;
    this.edit(removeLook(this.data, address));
  }

  /** Asks the tab to bring a look's row forward and focus its first control. */
  reveal(address: LookAddress): void {
    this.focusRequest = address;
  }

  /**
   * Asks the server for the units of the scenarios, unless that was done for
   * these scenarios at this revision already. An answer that a later request
   * overtook is dropped.
   *
   * Args:
   *   scenarios: The ids of the library's scenarios.
   *   revision: The project's revision.
   */
  loadScenarioUnits(
    scenarios: readonly string[],
    revision: number | undefined,
  ): void {
    const asked = `${revision}:${scenarios.join(",")}`;
    if (this.#unitsAsked === asked) return;
    this.#unitsAsked = asked;
    const mine = ++this.#unitsCall;
    void Promise.all(
      scenarios.map(async (id): Promise<[string, ScenarioUnit[] | null]> => {
        try {
          const answer = await unwrap(
            api.GET("/api/content/scenarios/{scenario_id}/units", {
              params: { path: { scenario_id: id } },
            }),
          );
          return [
            id,
            [...answer.units, ...answer.reserve]
              .filter((unit) => unit.id !== "")
              .map((unit) => ({
                id: unit.id,
                name: unit.name,
                model: unit.model,
              })),
          ];
        } catch {
          return [id, null];
        }
      }),
    ).then((loaded) => {
      if (mine === this.#unitsCall)
        this.scenarioUnits = Object.fromEntries(loaded);
    });
  }
}
