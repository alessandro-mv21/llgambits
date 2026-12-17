// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/svelte";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { project, type Problem } from "../state/project.svelte";
import Workspace from "./Workspace.svelte";

const get = vi.hoisted(() => vi.fn());
const put = vi.hoisted(() => vi.fn());
vi.mock("../api/client", async (original) => ({
  ...(await original<typeof import("../api/client")>()),
  api: { GET: get, PUT: put },
}));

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
  counts: {},
  problems: 0,
};

const skill = (id: string, name: string) => ({
  format: 2,
  id,
  name,
  max_distance: 4,
  effects: [{ effect: { type: "apply_status", status: "poison", turns: 3 } }],
});
const docs: Record<string, ReturnType<typeof skill>> = {};
let problems: Problem[] = [];

const entryOf = (id: string, name: string) => ({
  kind: "skills" as const,
  id,
  path: `content/skills/${id}.json`,
  name,
  problems: 0,
  playable: null,
  unplayable_reason: null,
});

function viewOf(id: string, hash: string) {
  return {
    kind: "skills",
    id,
    path: `content/skills/${id}.json`,
    text: "",
    hash,
    data: docs[id],
    summary: "Does things.",
    sentences: { "effects[0]": "Apply poison" },
    problems: [],
    uses: [],
    used_by: [],
  };
}

const ok = (data: unknown) => ({ data, response: new Response(null) });

const library = [entryOf("fireball", "Fireball"), entryOf("attack", "Attack")];

function openWorkspace(open: string[], active: string) {
  sessionStorage.setItem(
    "studio.tabs:/test",
    JSON.stringify({
      tabs: open.map((id) => ({ kind: "skills", id })),
      active: `skills/${active}`,
    }),
  );
  project.summary = summary;
  project.library = library;
  project.libraryLoaded = true;
  render(Workspace, { summary });
}

beforeEach(() => {
  sessionStorage.clear();
  project.close();
  problems = [];
  docs.fireball = skill("fireball", "Fireball");
  docs.attack = skill("attack", "Attack");
  get.mockReset();
  put.mockReset();
  get.mockImplementation(
    async (
      url: string,
      init?: { params?: { path?: { content_id?: string } } },
    ) => {
      if (url === "/api/project/revision") {
        return ok({ revision: 1, path: "/test" });
      }
      if (url === "/api/library") return ok(library);
      if (url === "/api/problems") return ok(problems);
      const id = init?.params?.path?.content_id ?? "";
      return ok(viewOf(id, `${id}-1`));
    },
  );
  put.mockImplementation(
    async (
      _url: string,
      init: {
        params: { path: { content_id: string } };
        body: { data: (typeof docs)[string] };
      },
    ) => {
      const id = init.params.path.content_id;
      docs[id] = init.body.data;
      return ok({ ...viewOf(id, `${id}-2`), revision: 2 });
    },
  );
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const properties = () =>
  screen.getByRole("complementary", { name: "Properties" });
const nameInput = () =>
  within(properties()).getByLabelText("Name") as HTMLInputElement;

describe("the editor in the workspace", () => {
  it("shows the form of the active tab in Properties, and saves an edit", async () => {
    openWorkspace(["fireball"], "fireball");
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
    await fireEvent.input(nameInput(), { target: { value: "Fireball 2" } });
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data.name).toBe("Fireball 2");
  });

  it("keeps the undo history of a tab when another tab is shown and back", async () => {
    openWorkspace(["fireball", "attack"], "fireball");
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
    await fireEvent.input(nameInput(), { target: { value: "Fireball 2" } });
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    await fireEvent.click(screen.getByRole("tab", { name: /Attack/ }));
    await waitFor(() => expect(nameInput().value).toBe("Attack"));
    await fireEvent.click(screen.getByRole("tab", { name: /Fireball/ }));
    await waitFor(() => expect(nameInput().value).toBe("Fireball 2"));
    await fireEvent.keyDown(nameInput(), { key: "z", ctrlKey: true });
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
    // Only a key inside the editor is the editor's: Ctrl+Z in the library's
    // search box is the browser's.
    const search = screen.getByLabelText("Search");
    expect(await fireEvent.keyDown(search, { key: "z", ctrlKey: true })).toBe(
      true,
    );
  });

  it("saves what is pending when its tab is closed", async () => {
    openWorkspace(["fireball", "attack"], "fireball");
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
    await fireEvent.input(nameInput(), { target: { value: "Closing" } });
    await fireEvent.click(
      screen.getByRole("button", { name: /Close Fireball/ }),
    );
    await waitFor(() => expect(put).toHaveBeenCalledOnce());
    expect(put.mock.calls[0][1].body.data.name).toBe("Closing");
  });

  describe("when a save keeps failing", () => {
    const failing = () => ({
      error: { error: { message: "The disk is full" } },
      response: new Response(null, { status: 500 }),
    });
    const closeButton = () =>
      screen.getByRole("button", { name: /Close Fireball/ });

    async function editUntilItFails() {
      openWorkspace(["fireball", "attack"], "fireball");
      await waitFor(() => expect(nameInput().value).toBe("Fireball"));
      const saved = put.getMockImplementation();
      put.mockImplementation(async () => failing());
      await fireEvent.input(nameInput(), { target: { value: "Lost" } });
      await waitFor(() => expect(put).toHaveBeenCalled());
      await waitFor(() =>
        expect(screen.getAllByText(/disk is full/i).length).toBeGreaterThan(0),
      );
      return saved;
    }

    it("asks before closing its tab, and keeps the tab if told to", async () => {
      await editUntilItFails();
      await fireEvent.click(closeButton());
      const dialog = await screen.findByRole("dialog", {
        name: "Close Fireball without saving?",
      });
      expect(dialog.textContent).toContain("The disk is full");
      const keep = within(dialog).getByRole("button", {
        name: "Keep the tab open",
      });
      expect(document.activeElement).toBe(keep);
      await fireEvent.click(keep);
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
      expect(screen.getByRole("tab", { name: /Fireball/ })).toBeTruthy();
    });

    it("closes the tab and loses the changes when told to", async () => {
      await editUntilItFails();
      await fireEvent.click(closeButton());
      await fireEvent.click(
        await screen.findByRole("button", {
          name: "Close and lose the changes",
        }),
      );
      await waitFor(() =>
        expect(screen.queryByRole("tab", { name: /Fireball/ })).toBeNull(),
      );
      expect(screen.getByRole("tab", { name: /Attack/ })).toBeTruthy();
    });

    it("closes without asking once the save works again", async () => {
      const works = await editUntilItFails();
      put.mockImplementation(works!);
      await fireEvent.click(closeButton());
      await waitFor(() =>
        expect(screen.queryByRole("tab", { name: /Fireball/ })).toBeNull(),
      );
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(put.mock.calls.at(-1)?.[1].body.data.name).toBe("Lost");
    });

    describe("leaving the project", () => {
      const closeProject = () =>
        fireEvent.click(screen.getByRole("button", { name: "Close project" }));
      const keepOpen = () =>
        screen.getByRole("button", { name: "Keep the project open" });

      async function paletteAction(label: string) {
        await fireEvent.keyDown(document.body, { key: "k", ctrlKey: true });
        await fireEvent.click(
          await screen.findByRole("option", { name: new RegExp(label) }),
        );
      }

      it("asks before closing the project, naming what would be lost, and keeps it if told to", async () => {
        const close = vi.spyOn(project, "close");
        await editUntilItFails();
        close.mockClear();
        await closeProject();
        const dialog = await screen.findByRole("dialog", {
          name: "Close the project without saving?",
        });
        expect(dialog.textContent).toContain("Fireball");
        expect(dialog.textContent).not.toContain("Attack");
        expect(document.activeElement).toBe(keepOpen());
        await fireEvent.click(keepOpen());
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        expect(close).not.toHaveBeenCalled();
        expect(screen.getByRole("tab", { name: /Fireball/ })).toBeTruthy();
      });

      it("closes the project and loses the changes when told to", async () => {
        const close = vi.spyOn(project, "close");
        await editUntilItFails();
        close.mockClear();
        await closeProject();
        await fireEvent.click(
          await screen.findByRole("button", {
            name: "Close and lose the changes",
          }),
        );
        await waitFor(() => expect(close).toHaveBeenCalledOnce());
      });

      it("asks the same before another project is opened from the palette", async () => {
        const close = vi.spyOn(project, "close");
        await editUntilItFails();
        close.mockClear();
        await paletteAction("Open another project");
        await screen.findByRole("dialog", {
          name: "Close the project without saving?",
        });
        expect(close).not.toHaveBeenCalled();
        await fireEvent.click(keepOpen());
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        expect(close).not.toHaveBeenCalled();
      });

      it("asks before closing the project from the palette too", async () => {
        const close = vi.spyOn(project, "close");
        await editUntilItFails();
        close.mockClear();
        await paletteAction("Close project");
        await screen.findByRole("dialog", {
          name: "Close the project without saving?",
        });
        expect(close).not.toHaveBeenCalled();
      });

      it("saves what is pending and closes without asking once the save works again", async () => {
        const close = vi.spyOn(project, "close");
        const works = await editUntilItFails();
        put.mockImplementation(works!);
        close.mockClear();
        await closeProject();
        await waitFor(() => expect(close).toHaveBeenCalledOnce());
        expect(screen.queryByRole("dialog")).toBeNull();
        expect(put.mock.calls.at(-1)?.[1].body.data.name).toBe("Lost");
      });
    });

    it("asks the browser before the page is left, and stops when the save works", async () => {
      const leave = () => {
        const event = new Event("beforeunload", { cancelable: true });
        window.dispatchEvent(event);
        return event.defaultPrevented;
      };
      openWorkspace(["fireball"], "fireball");
      await waitFor(() => expect(nameInput().value).toBe("Fireball"));
      expect(leave()).toBe(false);
      const works = put.getMockImplementation();
      put.mockImplementation(async () => failing());
      await fireEvent.input(nameInput(), { target: { value: "Lost" } });
      await waitFor(() => expect(leave()).toBe(true));
      put.mockImplementation(works!);
      await fireEvent.input(nameInput(), { target: { value: "Kept" } });
      await waitFor(() => expect(leave()).toBe(false));
    });
  });

  it("closes the project without asking when everything is saved", async () => {
    const close = vi.spyOn(project, "close");
    openWorkspace(["fireball"], "fireball");
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
    await fireEvent.input(nameInput(), { target: { value: "Pending" } });
    close.mockClear();
    await fireEvent.click(
      screen.getByRole("button", { name: "Close project" }),
    );
    await waitFor(() => expect(close).toHaveBeenCalledOnce());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(put.mock.calls.at(-1)?.[1].body.data.name).toBe("Pending");
  });

  it("opens the definition of a clicked problem, selects its entry and focuses the field", async () => {
    problems = [
      {
        path: "content/skills/fireball.json",
        kind: "skills",
        id: "fireball",
        field: "effects[0].effect.turns",
        message: "Must be positive",
      },
    ];
    openWorkspace(["attack"], "attack");
    project.problems = problems;
    await fireEvent.click(
      await screen.findByRole("row", { name: /fireball\.json/ }),
    );
    await waitFor(() =>
      expect(screen.getByRole("tab", { name: /Fireball/ })).toBeTruthy(),
    );
    await waitFor(() =>
      expect(document.activeElement).toBe(
        within(properties()).getByLabelText("Turns"),
      ),
    );
    expect(
      within(properties()).getByRole("heading", { name: "Effect 1" }),
    ).toBeTruthy();
  });

  it("shows what a definition picked in the library uses, until its tab is clicked again", async () => {
    openWorkspace(["fireball"], "fireball");
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
    await fireEvent.click(screen.getByRole("treeitem", { name: /Attack/ }));
    await waitFor(() =>
      expect(within(properties()).queryByLabelText("Name")).toBeNull(),
    );
    expect(within(properties()).getByText("Uses")).toBeTruthy();
    await fireEvent.click(screen.getByRole("tab", { name: /Fireball/ }));
    await waitFor(() => expect(nameInput().value).toBe("Fireball"));
  });
});
