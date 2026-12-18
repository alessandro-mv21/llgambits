// @vitest-environment jsdom
import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { presentation } from "../presentation/presentation.svelte";
import { project } from "../state/project.svelte";
import Workspace from "./Workspace.svelte";

// What the server's presentation.json holds.
const served = vi.hoisted(() => ({ data: { format: 1 } as object }));

// The looks of the board load from the server; the rest is left as it was.
vi.mock("../api/client", async (original) => {
  const real = await original<typeof import("../api/client")>();
  const answer = (data: unknown) => ({ data, response: new Response(null) });
  return {
    ...real,
    api: {
      GET: (url: string, ...rest: unknown[]) =>
        url === "/api/presentation"
          ? answer({
              data: served.data,
              hash: "h",
              problems: [],
              revision: 1,
            })
          : url === "/api/assets"
            ? answer([])
            : (real.api.GET as (...args: unknown[]) => unknown)(url, ...rest),
    },
  };
});

// jsdom lacks what the layout and the palette use.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

const summary = {
  name: "Test",
  path: "/test",
  revision: 1,
  seed: 1,
  team_colours: { player: "#2f7fd0", opponent: "#d4552f" },
  counts: {},
  problems: 0,
};
const fireball = { kind: "skills" as const, id: "fireball" };
const attack = { kind: "skills" as const, id: "attack" };

function openWorkspace(tabs = [fireball, attack], active = "skills/fireball") {
  sessionStorage.setItem("studio.tabs:/test", JSON.stringify({ tabs, active }));
  project.library = [
    {
      ...fireball,
      path: "content/skills/fireball.json",
      name: "Fireball",
      problems: 0,
      playable: null,
      unplayable_reason: null,
    },
  ];
  render(Workspace, { summary });
}

const tabNames = () =>
  screen
    .getAllByRole("tab")
    .map((t) => t.textContent?.trim())
    .filter(
      (t) =>
        !t?.startsWith("Problems") &&
        !["Replays", "Batch", "Trash"].includes(t ?? ""),
    );

beforeEach(() => {
  served.data = { format: 1 };
  presentation.forget();
  sessionStorage.clear();
  project.libraryLoaded = false;
});

describe("the looks of a project", () => {
  it("are loaded again when the same project is opened again", async () => {
    served.data = { format: 1, units: { knight: { colour: "#111111" } } };
    const first = render(Workspace, { summary });
    await waitFor(() =>
      expect(presentation.file.units?.knight?.colour).toBe("#111111"),
    );
    first.unmount();
    // The server numbers a reopened project's revisions from 1 again.
    served.data = { format: 1, units: { knight: { colour: "#222222" } } };
    render(Workspace, { summary });
    await waitFor(() =>
      expect(presentation.file.units?.knight?.colour).toBe("#222222"),
    );
  });
});

describe("closing tabs from the keyboard", () => {
  it("Delete on a tab moves focus to the tab that becomes active", async () => {
    openWorkspace();
    expect(tabNames()).toEqual(["Fireball", "attack"]);
    screen.getByRole("tab", { name: "Fireball" }).focus();
    await fireEvent.keyDown(document.activeElement!, { key: "Delete" });
    await waitFor(() => expect(tabNames()).toEqual(["attack"]));
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("tab", { name: "attack" }),
      ),
    );
  });

  it("Alt+W closes the active tab, whatever the character Option types", async () => {
    openWorkspace();
    await fireEvent.keyDown(document.body, {
      key: "∑",
      code: "KeyW",
      altKey: true,
    });
    await waitFor(() => expect(tabNames()).toEqual(["attack"]));
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("tab", { name: "attack" }),
      ),
    );
  });

  it("a held Alt+W closes one tab, not all of them", async () => {
    openWorkspace();
    await fireEvent.keyDown(document.body, { code: "KeyW", altKey: true });
    await waitFor(() => expect(tabNames()).toEqual(["attack"]));
    for (let i = 0; i < 3; i++) {
      await fireEvent.keyDown(document.body, {
        code: "KeyW",
        altKey: true,
        repeat: true,
      });
    }
    expect(tabNames()).toEqual(["attack"]);
    await fireEvent.keyDown(document.body, { code: "KeyW", altKey: true });
    await waitFor(() => expect(tabNames()).toEqual([]));
  });

  it("the last tab closes with the focus kept in the centre", async () => {
    openWorkspace([fireball], "skills/fireball");
    await fireEvent.keyDown(document.body, { code: "KeyW", altKey: true });
    await waitFor(() => expect(tabNames()).toEqual([]));
    await waitFor(() => expect(document.activeElement).not.toBe(document.body));
    expect(document.activeElement?.classList.contains("centre")).toBe(true);
  });

  it("Alt+W types in a text field instead of closing a tab", async () => {
    openWorkspace();
    const search = screen.getByLabelText("Search");
    search.focus();
    await fireEvent.keyDown(search, { code: "KeyW", key: "w", altKey: true });
    expect(tabNames()).toEqual(["Fireball", "attack"]);
    // Outside the field it still closes the active tab.
    await fireEvent.keyDown(document.body, { code: "KeyW", altKey: true });
    await waitFor(() => expect(tabNames()).toEqual(["attack"]));
  });

  it("Alt+W still closes the tab after a checkbox was ticked", async () => {
    openWorkspace();
    const box = screen.getByLabelText("With problems");
    box.focus();
    await fireEvent.keyDown(box, { code: "KeyW", altKey: true });
    await waitFor(() => expect(tabNames()).toEqual(["attack"]));
  });

  it("keeps the focus in the tabs when a tab's file vanishes", async () => {
    openWorkspace();
    screen.getByRole("tab", { name: "attack" }).focus();
    // The library, loaded, has no "attack": its tab closes under the focus.
    project.libraryLoaded = true;
    await waitFor(() => expect(tabNames()).toEqual(["Fireball"]));
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("tab", { name: "Fireball" }),
      ),
    );
  });

  it("Ctrl+W is left to the browser", async () => {
    openWorkspace();
    await fireEvent.keyDown(document.body, { key: "w", ctrlKey: true });
    expect(tabNames()).toEqual(["Fireball", "attack"]);
  });

  it("Alt+W does nothing while a dialog is open", async () => {
    openWorkspace();
    await fireEvent.keyDown(document.body, { key: "k", ctrlKey: true });
    await waitFor(() => screen.getByRole("combobox"));
    await fireEvent.keyDown(document.body, { code: "KeyW", altKey: true });
    expect(tabNames()).toEqual(["Fireball", "attack"]);
  });

  it("names the shortcut in the close button of the active tab", () => {
    openWorkspace();
    expect(
      screen.getByRole("button", { name: "Close Fireball" }).title,
    ).toMatch(/Alt\+W|Option\+W/);
  });
});

describe("the credits", () => {
  it("open from the command palette and close", async () => {
    openWorkspace();
    await fireEvent.keyDown(document.body, { key: "k", ctrlKey: true });
    await fireEvent.input(await screen.findByRole("combobox"), {
      target: { value: "credits" },
    });
    await fireEvent.click(
      await screen.findByRole("option", { name: "Credits" }),
    );
    const dialog = await screen.findByRole("dialog", { name: "Credits" });
    expect(dialog.textContent).toContain("game-icons.net");
    await fireEvent.click(screen.getByRole("button", { name: "Close" }));
    await waitFor(() =>
      expect(screen.queryByRole("dialog", { name: "Credits" })).toBeNull(),
    );
  });
});

describe("the help overlay", () => {
  it("opens on ? outside text fields and not inside them", async () => {
    openWorkspace();
    const field = document.createElement("input");
    field.type = "text";
    document.body.append(field);
    await fireEvent.keyDown(field, { key: "?" });
    expect(
      screen.queryByRole("dialog", { name: "Keyboard shortcuts" }),
    ).toBeNull();
    field.remove();

    await fireEvent.keyDown(document.body, { key: "?" });
    const dialog = await screen.findByRole("dialog", {
      name: "Keyboard shortcuts",
    });
    expect(dialog.textContent).toContain("Playing a battle");
  });

  it("opens from the top bar", async () => {
    openWorkspace();
    await fireEvent.click(
      screen.getByRole("button", { name: "Keyboard shortcuts" }),
    );
    await screen.findByRole("dialog", { name: "Keyboard shortcuts" });
  });
});
