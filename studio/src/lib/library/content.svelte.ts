import { api, asApiError, unwrap, type ApiError } from "../api/client";
import type { components } from "../api/schema";
import { tabKey, type TabRef } from "../state/tabs.svelte";

export type ContentView = components["schemas"]["ContentView"];

/**
 * Loads one definition (`GET /api/content/{kind}/{id}`) for a component.
 *
 * Call `load` again to refresh: the view stays on screen while the new answer
 * is on its way, unless the definition is another one. An answer that was
 * overtaken by a later call is dropped.
 */
export class ContentLoader {
  /** The definition; null before the first answer, or after an error. */
  view: ContentView | null = $state(null);
  /** Why the last load failed; null when it did not. */
  error: ApiError | null = $state(null);

  #call = 0;
  #key: string | null = null;

  /** Loads a definition, or forgets everything for null. */
  async load(ref: TabRef | null): Promise<void> {
    const call = ++this.#call;
    const key = ref === null ? null : tabKey(ref);
    if (key !== this.#key) {
      this.#key = key;
      this.view = null;
      this.error = null;
    }
    if (ref === null) return;
    try {
      const view = await unwrap(
        api.GET("/api/content/{kind}/{content_id}", {
          params: { path: { kind: ref.kind, content_id: ref.id } },
        }),
      );
      if (call !== this.#call) return;
      this.view = view;
      this.error = null;
    } catch (error) {
      if (call !== this.#call) return;
      this.view = null;
      this.error = asApiError(error);
    }
  }
}
