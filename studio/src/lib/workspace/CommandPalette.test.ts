// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import CommandPalette from "./CommandPalette.svelte";

// jsdom does not implement the modal methods of <dialog>.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.removeAttribute("open");
  this.dispatchEvent(new Event("close"));
};

const type = (input: HTMLElement, value: string) =>
  fireEvent.input(input, { target: { value } });
const press = (input: HTMLElement, key: string) =>
  fireEvent.keyDown(input, { key });

function setup() {
  const run = { theme: vi.fn(), fireball: vi.fn(), attack: vi.fn() };
  const items = [
    { id: "a", label: "Switch theme", run: run.theme },
    { id: "b", label: "Open skill Fireball", run: run.fireball },
    { id: "c", label: "Open skill Attack", run: run.attack },
  ];
  render(CommandPalette, { open: true, items });
  return { run, input: screen.getByRole("combobox") };
}

describe("CommandPalette", () => {
  it("lists every item, then filters as one types", async () => {
    const { input } = setup();
    expect(screen.getAllByRole("option")).toHaveLength(3);
    await type(input, "fb");
    expect(
      screen.getAllByRole("option").map((o) => o.textContent?.trim()),
    ).toEqual(["Open skill Fireball"]);
  });

  it("says when nothing matches", async () => {
    const { input } = setup();
    await type(input, "zzz");
    expect(screen.queryAllByRole("option")).toHaveLength(0);
    expect(screen.getByRole("status").textContent).toContain("zzz");
  });

  it("moves with the arrows and runs the chosen item on Enter", async () => {
    const { run, input } = setup();
    await type(input, "skill");
    await press(input, "ArrowDown");
    await press(input, "Enter");
    // Both match equally; the shorter text, Attack, comes first.
    expect(run.fireball).toHaveBeenCalledOnce();
    expect(run.attack).not.toHaveBeenCalled();
  });

  it("runs the first match on Enter", async () => {
    const { run, input } = setup();
    await type(input, "theme");
    await press(input, "Enter");
    expect(run.theme).toHaveBeenCalledOnce();
  });

  it("runs an item that is clicked", async () => {
    const { run } = setup();
    await fireEvent.click(screen.getByText("Open skill Attack"));
    expect(run.attack).toHaveBeenCalledOnce();
  });
});
