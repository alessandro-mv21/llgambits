import type { TabRef } from "./tabs.svelte";

/**
 * The definition the Properties panel describes: the one picked in the
 * library, or the active tab, whichever the designer touched last.
 */
class Selection {
  current: TabRef | null = $state(null);

  /** Selects a definition; null selects none. */
  set(ref: TabRef | null): void {
    this.current = ref === null ? null : { kind: ref.kind, id: ref.id };
  }
}

export const selection = new Selection();
