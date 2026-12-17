import { describe, expect, it } from "vitest";
import { PRESENTATION, tabKey, TabsState } from "./tabs.svelte";

function memoryStorage(): Storage {
  const data = new Map<string, string>();
  return {
    get length() {
      return data.size;
    },
    clear: () => data.clear(),
    getItem: (key) => data.get(key) ?? null,
    key: (index) => [...data.keys()][index] ?? null,
    removeItem: (key) => void data.delete(key),
    setItem: (key, value) => void data.set(key, value),
  };
}

const fireball = { kind: "skills", id: "fireball" };
const attack = { kind: "skills", id: "attack" };
const goblin = { kind: "units", id: "goblin" };

describe("TabsState", () => {
  it("opens one tab per definition and focuses it again", () => {
    const tabs = new TabsState(null, "/p");
    tabs.open(fireball);
    tabs.open(attack);
    tabs.open({ ...fireball });
    expect(tabs.list).toEqual([fireball, attack]);
    expect(tabs.active).toEqual(fireball);
  });

  it("renames a tab in place, keeping its position and whether it is active", () => {
    const tabs = new TabsState(null, "/p");
    tabs.open(fireball);
    tabs.open(attack);
    tabs.open(goblin);
    tabs.focus(attack);
    tabs.rename(attack, "strike");
    expect(tabs.list.map(tabKey)).toEqual([
      "skills/fireball",
      "skills/strike",
      "units/goblin",
    ]);
    expect(tabs.active).toEqual({ kind: "skills", id: "strike" });
    tabs.rename(fireball, "bolt");
    expect(tabs.active).toEqual({ kind: "skills", id: "strike" });
    tabs.rename({ kind: "skills", id: "nothing" }, "other");
    expect(tabs.list).toHaveLength(3);
  });

  it("remembers a renamed tab across a reload", () => {
    const storage = memoryStorage();
    const tabs = new TabsState(storage, "/p");
    tabs.open(fireball);
    tabs.rename(fireball, "bolt");
    expect(new TabsState(storage, "/p").list).toEqual([
      { kind: "skills", id: "bolt" },
    ]);
  });

  it("focuses only tabs that are open", () => {
    const tabs = new TabsState(null, "/p");
    tabs.open(fireball);
    tabs.open(attack);
    tabs.focus(fireball);
    expect(tabs.active).toEqual(fireball);
    tabs.focus(goblin);
    expect(tabs.active).toEqual(fireball);
  });

  it("activates the right neighbour on closing, else the left one", () => {
    const tabs = new TabsState(null, "/p");
    tabs.open(fireball);
    tabs.open(attack);
    tabs.open(goblin);
    tabs.focus(attack);
    tabs.closeActive();
    expect(tabs.active).toEqual(goblin);
    tabs.closeActive();
    expect(tabs.active).toEqual(fireball);
    tabs.closeActive();
    expect(tabs.active).toBeNull();
    expect(tabs.list).toEqual([]);
  });

  it("keeps the active tab when another one closes", () => {
    const tabs = new TabsState(null, "/p");
    tabs.open(fireball);
    tabs.open(attack);
    tabs.close(fireball);
    expect(tabs.active).toEqual(attack);
  });

  it("is remembered per project", () => {
    const storage = memoryStorage();
    const a = new TabsState(storage, "/a");
    a.open(fireball);
    a.open(goblin);
    a.focus(fireball);
    const again = new TabsState(storage, "/a");
    expect(again.list).toEqual([fireball, goblin]);
    expect(again.active).toEqual(fireball);
    expect(new TabsState(storage, "/b").list).toEqual([]);
  });

  it("starts empty on stored values it cannot use", () => {
    const storage = memoryStorage();
    storage.setItem("studio.tabs:/p", "{");
    expect(new TabsState(storage, "/p").list).toEqual([]);
    storage.setItem(
      "studio.tabs:/p",
      JSON.stringify({
        tabs: [fireball, fireball, 3, { kind: "x" }],
        active: "units/gone",
      }),
    );
    const tabs = new TabsState(storage, "/p");
    expect(tabs.list).toEqual([fireball]);
    expect(tabs.active).toEqual(fireball);
  });

  it("has a tab for the presentation, which is no definition and has no id", () => {
    const tabs = new TabsState(null, "/p");
    tabs.open(fireball);
    tabs.open(PRESENTATION);
    tabs.open({ kind: "presentation" });
    expect(tabs.list).toEqual([fireball, PRESENTATION]);
    expect(tabs.active).toEqual(PRESENTATION);
    expect(tabs.activeDefinition).toBeNull();
    tabs.focus(fireball);
    expect(tabs.activeDefinition).toEqual(fireball);
    // A rename of a definition leaves it alone.
    tabs.rename(fireball, "bolt");
    expect(tabs.list).toEqual([{ kind: "skills", id: "bolt" }, PRESENTATION]);
  });

  it("remembers the presentation tab", () => {
    const storage = memoryStorage();
    const tabs = new TabsState(storage, "/p");
    tabs.open(fireball);
    tabs.open(PRESENTATION);
    const again = new TabsState(storage, "/p");
    expect(again.list).toEqual([fireball, PRESENTATION]);
    expect(again.active).toEqual(PRESENTATION);
  });
});
