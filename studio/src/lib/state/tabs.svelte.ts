/** A content open in a tab. */
export interface TabRef {
  kind: string;
  id: string;
}

/** Key of a tab: one tab at most per definition. `kind` never holds a "/". */
export function tabKey(ref: TabRef): string {
  return `${ref.kind}/${ref.id}`;
}

interface Stored {
  tabs: TabRef[];
  active: string | null;
}

function storageKey(scope: string): string {
  return `studio.tabs:${scope}`;
}

function isRef(value: unknown): value is TabRef {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return typeof v.kind === "string" && typeof v.id === "string";
}

function load(storage: Storage | null, scope: string): Stored {
  const empty: Stored = { tabs: [], active: null };
  try {
    const raw = storage?.getItem(storageKey(scope)) ?? null;
    if (raw === null) return empty;
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null) return empty;
    const v = value as Record<string, unknown>;
    if (!Array.isArray(v.tabs)) return empty;
    const seen: string[] = [];
    const tabs: TabRef[] = [];
    for (const item of v.tabs) {
      if (!isRef(item)) continue;
      const ref = { kind: item.kind, id: item.id };
      if (seen.includes(tabKey(ref))) continue;
      seen.push(tabKey(ref));
      tabs.push(ref);
    }
    const active =
      typeof v.active === "string" && seen.includes(v.active) ? v.active : null;
    return { tabs, active: active ?? (tabs[0] ? tabKey(tabs[0]) : null) };
  } catch {
    return empty;
  }
}

/**
 * The tabs of the centre area of one project.
 *
 * Each content (kind and id) has at most one tab. The list and the active tab
 * are kept in `sessionStorage` under the scope, so a reload brings them back
 * and another project (another scope) has its own.
 */
export class TabsState {
  /** The open tabs, left to right. */
  list: TabRef[] = $state([]);
  /** Key of the active tab; null when there are no tabs. */
  activeKey: string | null = $state(null);

  readonly #storage: Storage | null;
  readonly #scope: string;

  /**
   * Args:
   *   storage: Where the tabs are remembered; null when there is none.
   *   scope: What the tabs belong to, such as the path of the project.
   */
  constructor(storage: Storage | null, scope: string) {
    this.#storage = storage;
    this.#scope = scope;
    const stored = load(storage, scope);
    this.list = stored.tabs;
    this.activeKey = stored.active;
  }

  /** The active tab, or null. */
  get active(): TabRef | null {
    return this.list.find((tab) => tabKey(tab) === this.activeKey) ?? null;
  }

  /** Opens a tab for the content, or just focuses the one it already has. */
  open(ref: TabRef): void {
    const key = tabKey(ref);
    if (!this.list.some((tab) => tabKey(tab) === key)) {
      this.list.push({ kind: ref.kind, id: ref.id });
    }
    this.activeKey = key;
    this.#save();
  }

  /** Makes an open tab the active one; unknown tabs are ignored. */
  focus(ref: TabRef): void {
    const key = tabKey(ref);
    if (!this.list.some((tab) => tabKey(tab) === key)) return;
    this.activeKey = key;
    this.#save();
  }

  /**
   * Closes a tab. When it was the active one, the tab on its right becomes
   * active, or the one on its left if it was the last.
   */
  close(ref: TabRef): void {
    const key = tabKey(ref);
    const index = this.list.findIndex((tab) => tabKey(tab) === key);
    if (index < 0) return;
    this.list.splice(index, 1);
    if (this.activeKey === key) {
      const next = this.list[index] ?? this.list[index - 1];
      this.activeKey = next ? tabKey(next) : null;
    }
    this.#save();
  }

  /**
   * Gives an open tab another id, as when the definition was renamed: it
   * keeps its place, and stays active if it was. Unknown tabs are ignored.
   */
  rename(ref: TabRef, id: string): void {
    const key = tabKey(ref);
    const tab = this.list.find((item) => tabKey(item) === key);
    if (!tab) return;
    tab.id = id;
    if (this.activeKey === key) this.activeKey = tabKey(tab);
    this.#save();
  }

  /** Closes the active tab, if there is one. */
  closeActive(): void {
    const active = this.active;
    if (active) this.close(active);
  }

  #save(): void {
    try {
      this.#storage?.setItem(
        storageKey(this.#scope),
        JSON.stringify({
          tabs: $state.snapshot(this.list),
          active: this.activeKey,
        } satisfies Stored),
      );
    } catch {
      // The tabs only last until the page is closed.
    }
  }
}

/**
 * A string for the `id` attributes that tie a tab to its panel. It holds no
 * whitespace, which an `id` cannot, whatever the content id is.
 */
export function tabDomId(ref: TabRef): string {
  return `tab-${encodeURIComponent(tabKey(ref))}`;
}
