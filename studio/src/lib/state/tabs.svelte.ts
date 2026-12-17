/** A definition open in a tab. */
export interface TabRef {
  kind: string;
  id: string;
}

/** The tab of the presentation: it edits a file that is not a definition, so it has no id. */
export interface PresentationTab {
  kind: "presentation";
}

/** What a tab can hold. */
export type Tab = TabRef | PresentationTab;

/** The presentation's file, relative to the project; the `path` of its problems. */
export const PRESENTATION_FILE = "presentation.json";

/** The one tab of the presentation. */
export const PRESENTATION: PresentationTab = { kind: "presentation" };

/** Whether a tab holds a definition, which has an id, a kind of content and a library entry. */
export function isDefinition(tab: Tab): tab is TabRef {
  return tab.kind !== PRESENTATION.kind;
}

/**
 * Key of a tab: one tab at most per definition, and one for the presentation.
 * `kind` never holds a "/".
 */
export function tabKey(ref: Tab): string {
  return isDefinition(ref) ? `${ref.kind}/${ref.id}` : ref.kind;
}

interface Stored {
  tabs: Tab[];
  active: string | null;
}

function storageKey(scope: string): string {
  return `studio.tabs:${scope}`;
}

/** Reads a tab from what the storage held; null when it is not one. */
function readTab(value: unknown): Tab | null {
  if (typeof value !== "object" || value === null) return null;
  const v = value as Record<string, unknown>;
  if (v.kind === PRESENTATION.kind) return { kind: PRESENTATION.kind };
  return typeof v.kind === "string" && typeof v.id === "string"
    ? { kind: v.kind, id: v.id }
    : null;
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
    const tabs: Tab[] = [];
    for (const item of v.tabs) {
      const tab = readTab(item);
      if (tab === null || seen.includes(tabKey(tab))) continue;
      seen.push(tabKey(tab));
      tabs.push(tab);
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
 * Each content (kind and id) has at most one tab, and so has the presentation. The list and the active tab
 * are kept in `sessionStorage` under the scope, so a reload brings them back
 * and another project (another scope) has its own.
 */
export class TabsState {
  /** The open tabs, left to right. */
  list: Tab[] = $state([]);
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
  get active(): Tab | null {
    return this.list.find((tab) => tabKey(tab) === this.activeKey) ?? null;
  }

  /** The active tab when it holds a definition; null when it does not, or there is none. */
  get activeDefinition(): TabRef | null {
    const tab = this.active;
    return tab !== null && isDefinition(tab) ? tab : null;
  }

  /** Opens a tab for the content, or just focuses the one it already has. */
  open(ref: Tab): void {
    const key = tabKey(ref);
    if (!this.list.some((tab) => tabKey(tab) === key)) {
      this.list.push(
        isDefinition(ref) ? { kind: ref.kind, id: ref.id } : { ...ref },
      );
    }
    this.activeKey = key;
    this.#save();
  }

  /** Makes an open tab the active one; unknown tabs are ignored. */
  focus(ref: Tab): void {
    const key = tabKey(ref);
    if (!this.list.some((tab) => tabKey(tab) === key)) return;
    this.activeKey = key;
    this.#save();
  }

  /**
   * Closes a tab. When it was the active one, the tab on its right becomes
   * active, or the one on its left if it was the last.
   */
  close(ref: Tab): void {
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
    if (!tab || !isDefinition(tab)) return;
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
export function tabDomId(ref: Tab): string {
  return `tab-${encodeURIComponent(tabKey(ref))}`;
}
