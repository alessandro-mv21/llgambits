<script lang="ts">
  import ChevronDown from "@lucide/svelte/icons/chevron-down";
  import ChevronRight from "@lucide/svelte/icons/chevron-right";
  import Ellipsis from "@lucide/svelte/icons/ellipsis";
  import Plus from "@lucide/svelte/icons/plus";
  import { tick } from "svelte";
  import type { ApiError } from "../api/client";
  import { groupLibrary } from "../library";
  import { kindLabel, type Kind } from "../kinds";
  import { displayName, type LibraryEntry } from "../state/project.svelte";
  import { tabKey, type TabRef } from "../state/tabs.svelte";
  import Badge from "../ui/Badge.svelte";
  import IconButton from "../ui/IconButton.svelte";
  import Menu, { type MenuItem } from "../ui/Menu.svelte";
  import TextField from "../ui/TextField.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";

  interface Props {
    entries: LibraryEntry[];
    /** Why the library could not be loaded; shown with a Retry button. */
    error: ApiError | null;
    onretry: () => void;
    /** The definition the Properties panel describes. */
    selected: TabRef | null;
    /** A definition was picked: describe it. */
    onselect: (ref: TabRef) => void;
    /** A definition was asked for: open it in a tab. */
    onopen: (ref: TabRef) => void;
    /** A new definition of a kind was asked for. */
    onnew: (kind: Kind) => void;
    /** A copy of a definition was asked for. */
    onduplicate: (ref: TabRef) => void;
    /** A new id for a definition was asked for. */
    onrename: (ref: TabRef) => void;
    /** Deleting a definition was asked for. */
    ondelete: (ref: TabRef) => void;
  }

  let {
    entries,
    error,
    onretry,
    selected,
    onselect,
    onopen,
    onnew,
    onduplicate,
    onrename,
    ondelete,
  }: Props = $props();

  const uid = $props.id();
  let query = $state("");
  let problemsOnly = $state(false);
  /** Kinds the designer folded. */
  let folded: string[] = $state([]);
  let focusedKey: string | null = $state(null);
  let tree: HTMLElement | undefined = $state();
  /** The open menu: for which item, and where it opens. */
  let menu: { node: Node; x: number; y: number } | null = $state(null);

  const groups = $derived(groupLibrary(entries, query, problemsOnly));
  const filtering = $derived(query.trim() !== "" || problemsOnly);

  interface Node {
    /** `kind:<kind>` for a kind, `entry:<kind>/<id>` for a definition. */
    key: string;
    kind: Kind;
    entry?: LibraryEntry;
  }

  const isOpen = (kind: string) => !folded.includes(kind);
  const kindKey = (kind: string) => `kind:${kind}`;
  const entryKey = (ref: TabRef) => `entry:${tabKey(ref)}`;

  // The items the keyboard can reach, top to bottom.
  const visible: Node[] = $derived(
    groups.flatMap((group) => [
      { key: kindKey(group.kind), kind: group.kind },
      ...(isOpen(group.kind)
        ? group.entries.map((entry) => ({
            key: entryKey(entry),
            kind: group.kind,
            entry,
          }))
        : []),
    ]),
  );
  // One item is a tab stop: the one last focused, else the first.
  const stop = $derived(
    visible.some((n) => n.key === focusedKey)
      ? focusedKey
      : (visible[0]?.key ?? null),
  );

  async function focusKey(key: string) {
    focusedKey = key;
    await tick();
    tree
      ?.querySelector<HTMLElement>(`[data-key="${CSS.escape(key)}"]`)
      ?.focus();
  }

  /** Moves the focus to the item that is the tree's tab stop. */
  export function focus(): void {
    if (stop !== null) void focusKey(stop);
  }

  function toggle(kind: string) {
    folded = isOpen(kind)
      ? [...folded, kind]
      : folded.filter((k) => k !== kind);
  }

  function nodeOf(event: Event): Node | undefined {
    const item = (event.target as Element).closest<HTMLElement>("[data-key]");
    return visible.find((n) => n.key === item?.dataset.key);
  }

  // The buttons inside an item do their own work.
  const inButton = (event: Event) =>
    (event.target as Element).closest("button") !== null;

  function onclick(event: MouseEvent) {
    if (inButton(event)) return;
    const node = nodeOf(event);
    if (!node) return;
    focusedKey = node.key;
    if (node.entry) onselect(node.entry);
    else toggle(node.kind);
  }

  /** A double click opens a definition: it must not select the name too. */
  function onmousedown(event: MouseEvent) {
    if (event.detail > 1) event.preventDefault();
  }

  function ondblclick(event: MouseEvent) {
    if (inButton(event)) return;
    const node = nodeOf(event);
    if (node?.entry) onopen(node.entry);
  }

  /** Opens the menu of an item at a point of the window. */
  function openMenu(node: Node, x: number, y: number) {
    focusedKey = node.key;
    menu = { node, x, y };
  }

  /** Opens the menu below an element. */
  function openMenuAt(node: Node, anchor: Element) {
    const box = anchor.getBoundingClientRect();
    openMenu(node, box.left, box.bottom);
  }

  function oncontextmenu(event: MouseEvent) {
    const node = nodeOf(event);
    if (!node) return;
    event.preventDefault();
    openMenu(node, event.clientX, event.clientY);
  }

  const menuItems = (node: Node): MenuItem[] => {
    const entry = node.entry;
    if (!entry) {
      return [
        {
          label: `New ${kindLabel(node.kind)}`,
          run: () => onnew(node.kind),
        },
      ];
    }
    return [
      {
        label: "Open",
        run: () => {
          onselect(entry);
          onopen(entry);
        },
      },
      { label: "Duplicate", run: () => onduplicate(entry) },
      { label: "Rename", shortcut: "F2", run: () => onrename(entry) },
      { label: "Delete", shortcut: "Delete", run: () => ondelete(entry) },
    ];
  };

  function onkeydown(event: KeyboardEvent) {
    if (event.altKey || event.ctrlKey || event.metaKey || inButton(event)) {
      return;
    }
    const node = nodeOf(event);
    if (!node) return;
    if (
      event.key === "ContextMenu" ||
      (event.key === "F10" && event.shiftKey)
    ) {
      event.preventDefault();
      const row = (event.target as Element).querySelector(".row");
      if (row) openMenuAt(node, row);
      return;
    }
    const index = visible.indexOf(node);
    const hasChildren =
      !node.entry &&
      groups.find((g) => g.kind === node.kind)!.entries.length > 0;
    let handled = true;
    switch (event.key) {
      case "ArrowDown":
        if (index < visible.length - 1) void focusKey(visible[index + 1].key);
        break;
      case "ArrowUp":
        if (index > 0) void focusKey(visible[index - 1].key);
        break;
      case "Home":
        void focusKey(visible[0].key);
        break;
      case "End":
        void focusKey(visible[visible.length - 1].key);
        break;
      case "ArrowRight":
        if (hasChildren && !isOpen(node.kind)) toggle(node.kind);
        else if (hasChildren) void focusKey(visible[index + 1].key);
        break;
      case "ArrowLeft":
        if (node.entry) void focusKey(kindKey(node.kind));
        else if (hasChildren && isOpen(node.kind)) toggle(node.kind);
        break;
      case "Enter":
        if (node.entry) {
          onselect(node.entry);
          onopen(node.entry);
        } else toggle(node.kind);
        break;
      case " ":
        if (node.entry) onselect(node.entry);
        else toggle(node.kind);
        break;
      case "F2":
        if (node.entry) onrename(node.entry);
        break;
      case "Delete":
        if (node.entry) ondelete(node.entry);
        break;
      default:
        handled = false;
    }
    if (handled) event.preventDefault();
  }

  const plural = (n: number, one: string) =>
    `${n} ${n === 1 ? one : one + "s"}`;

  function describe(entry: LibraryEntry): string {
    const parts: string[] = [];
    if (entry.problems > 0) parts.push(plural(entry.problems, "problem"));
    if (entry.playable === false) {
      parts.push(`Unplayable: ${entry.unplayable_reason ?? "it has problems"}`);
    }
    return parts.join(". ");
  }
</script>

<div class="library">
  <div class="tools">
    <TextField
      label="Search"
      type="search"
      placeholder="Name or id"
      bind:value={query}
      autocomplete="off"
      spellcheck={false}
    />
    <label class="check">
      <input type="checkbox" bind:checked={problemsOnly} />
      With problems
    </label>
  </div>

  {#if error}
    <ErrorNotice {error} {onretry} />
  {/if}

  <ul
    role="tree"
    aria-label="Library"
    bind:this={tree}
    {onclick}
    {ondblclick}
    {onmousedown}
    {onkeydown}
    {oncontextmenu}
  >
    {#each groups as group, g (group.kind)}
      {@const hasChildren = group.entries.length > 0}
      <li
        role="treeitem"
        aria-selected="false"
        aria-expanded={hasChildren ? isOpen(group.kind) : undefined}
        aria-label="{group.label}, {group.entries.length}"
        data-key={kindKey(group.kind)}
        tabindex={stop === kindKey(group.kind) ? 0 : -1}
      >
        <div class="row kind">
          <span class="chevron" aria-hidden="true">
            {#if hasChildren}
              {#if isOpen(group.kind)}
                <ChevronDown size={14} />
              {:else}
                <ChevronRight size={14} />
              {/if}
            {/if}
          </span>
          <span class="label" aria-hidden="true">{group.label}</span><span
            class="count"
            aria-hidden="true"
          >
            {group.entries.length}
          </span>
          <span class="tools-row">
            <IconButton
              icon={Plus}
              label="New {kindLabel(group.kind)}"
              tabindex={stop === kindKey(group.kind) ? 0 : -1}
              onclick={() => onnew(group.kind)}
            />
          </span>
        </div>
        {#if hasChildren && isOpen(group.kind)}
          <ul role="group">
            {#each group.entries as entry, i (entry.id)}
              {@const note = describe(entry)}
              {@const picked =
                selected !== null && tabKey(selected) === tabKey(entry)}
              <li
                role="treeitem"
                aria-selected={picked}
                aria-label={displayName(entry)}
                aria-describedby={note ? `${uid}-${g}-${i}` : undefined}
                data-key={entryKey(entry)}
                tabindex={stop === entryKey(entry) ? 0 : -1}
              >
                <div class="row entry" class:picked title={entry.path}>
                  <span class="chevron"></span>
                  {#if entry.name !== null}
                    <span class="name" aria-hidden="true">{entry.name}</span>
                  {/if}
                  <code
                    class="id"
                    class:primary={entry.name === null}
                    aria-hidden="true"
                  >
                    {entry.id}
                  </code>
                  <span class="marks" aria-hidden="true">
                    {#if entry.playable === false}
                      <span title={entry.unplayable_reason ?? undefined}>
                        <Badge>Unplayable</Badge>
                      </span>
                    {/if}
                    {#if entry.problems > 0}
                      <span title={plural(entry.problems, "problem")}>
                        <Badge tone="danger">{entry.problems}</Badge>
                      </span>
                    {/if}
                  </span>
                  <span class="tools-row">
                    <IconButton
                      icon={Ellipsis}
                      label="Actions for {displayName(entry)}"
                      aria-haspopup="menu"
                      aria-expanded={menu?.node.key === entryKey(entry)}
                      tabindex={stop === entryKey(entry) ? 0 : -1}
                      onclick={(event) =>
                        openMenuAt(
                          { key: entryKey(entry), kind: group.kind, entry },
                          event.currentTarget,
                        )}
                    />
                  </span>
                </div>
                {#if note}<span hidden id="{uid}-{g}-{i}">{note}</span>{/if}
              </li>
            {/each}
          </ul>
        {/if}
      </li>
    {/each}
  </ul>

  {#if menu}
    <Menu
      label={menu.node.entry
        ? displayName(menu.node.entry)
        : `New ${kindLabel(menu.node.kind)}`}
      items={menuItems(menu.node)}
      x={menu.x}
      y={menu.y}
      onclose={() => (menu = null)}
    />
  {/if}

  {#if entries.length > 0 && filtering && groups.every((g) => g.entries.length === 0)}
    <p class="none">Nothing matches.</p>
  {:else if entries.length === 0 && !error}
    <p class="none">This project has no content yet.</p>
  {/if}
</div>

<style>
  .library {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
    padding: var(--space-2);
  }
  .tools {
    position: sticky;
    top: 0;
    z-index: 1;
    padding-bottom: var(--space-2);
    background: var(--paper);
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  .check {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    font-size: var(--text-sm);
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  li {
    outline: none;
  }
  .row {
    display: flex;
    align-items: center;
    gap: var(--space-2);
    min-height: 28px;
    padding: 0 var(--space-2);
    border-radius: var(--radius-sm);
    border-left: 2px solid transparent;
    cursor: pointer;
    font-size: var(--text-sm);
  }
  .row:hover {
    background: var(--sunken);
  }
  li:focus-visible > .row {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }
  .picked {
    background: var(--sunken);
    border-left-color: var(--accent);
  }
  .chevron {
    display: inline-flex;
    flex: none;
    width: 14px;
    color: var(--ink-muted);
  }
  .kind .label {
    font-weight: 600;
  }
  .count {
    margin-left: var(--space-2);
    color: var(--ink-muted);
    font-size: var(--text-xs);
  }
  [role="group"] .row {
    padding-left: var(--space-4);
  }
  .name {
    flex: 0 1 auto;
    min-width: 4ch;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .id {
    flex: 0 5 auto;
    min-width: 0;
    color: var(--ink-muted);
    font-size: var(--text-xs);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .id.primary {
    color: var(--ink);
  }
  .marks {
    display: flex;
    gap: var(--space-1);
    margin-left: auto;
  }
  /* A definition's menu button shows when its row is hovered, focused or
     picked; the New button of a kind is always there. */
  .tools-row {
    display: flex;
    margin-left: auto;
    opacity: 0;
  }
  .marks + .tools-row {
    margin-left: 0;
  }
  .kind .tools-row,
  .row:hover .tools-row,
  .row:focus-within .tools-row,
  li:focus-visible > .row .tools-row,
  .picked .tools-row {
    opacity: 1;
  }
  .tools-row :global(.icon-button) {
    width: 24px;
    height: 24px;
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
