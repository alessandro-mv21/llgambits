// @vitest-environment jsdom
import { fireEvent, render, screen, within } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import EntryList from "./EntryList.svelte";

function mount(
  props: Partial<Parameters<typeof render<typeof EntryList>>[1]> = {},
) {
  const handlers = {
    onselect: vi.fn(),
    onadd: vi.fn(),
    onduplicate: vi.fn(),
    ondelete: vi.fn(),
    onmove: vi.fn(),
  };
  render(EntryList, {
    title: "Effects",
    singular: "effect",
    list: "effects",
    count: 3,
    sentences: {
      "effects[0]": "Deal 5 damage",
      "effects[1]": null,
      "effects[2]": "Heal 3",
    },
    problemsOf: (path: string) =>
      path === "effects[2]" ? ["Heals nobody"] : [],
    selected: "effects[0]",
    variants: null,
    ...handlers,
    ...props,
  });
  return handlers;
}

const rows = () => screen.getAllByRole("listitem");

describe("EntryList", () => {
  it("reads each entry as its sentence, with a marker for the incomplete and the wrong", () => {
    mount();
    expect(rows()).toHaveLength(3);
    expect(rows()[0].textContent).toContain("Deal 5 damage");
    expect(rows()[1].textContent).toContain("Incomplete effect");
    expect(rows()[1].textContent).toContain(
      "Problem: this effect is incomplete.",
    );
    expect(rows()[2].textContent).toContain("Problem: Heals nobody");
    expect(rows()[0].textContent).not.toContain("Problem");
    expect(
      within(rows()[0])
        .getByRole("button", { name: /Deal 5 damage/ })
        .getAttribute("aria-current"),
    ).toBe("true");
  });

  it("selects, duplicates, deletes and adds", async () => {
    const handlers = mount();
    await fireEvent.click(
      within(rows()[2]).getByRole("button", { name: /Heal 3/ }),
    );
    expect(handlers.onselect).toHaveBeenCalledWith("effects[2]");
    await fireEvent.click(
      screen.getByRole("button", { name: "Duplicate effect 2" }),
    );
    expect(handlers.onduplicate).toHaveBeenCalledWith(1);
    await fireEvent.click(
      screen.getByRole("button", { name: "Delete effect 3" }),
    );
    expect(handlers.ondelete).toHaveBeenCalledWith(2);
    await fireEvent.click(screen.getByRole("button", { name: "Add effect" }));
    expect(handlers.onadd).toHaveBeenCalledWith();
  });

  it("moves with Alt+Up and Alt+Down, not past the ends, and not with other keys", async () => {
    const handlers = mount();
    const [first, second, third] = rows().map(
      (row) => within(row).getAllByRole("button")[0],
    );
    await fireEvent.keyDown(first, { key: "ArrowUp", altKey: true });
    await fireEvent.keyDown(third, { key: "ArrowDown", altKey: true });
    await fireEvent.keyDown(second, { key: "ArrowDown" });
    await fireEvent.keyDown(second, {
      key: "ArrowDown",
      altKey: true,
      shiftKey: true,
    });
    expect(handlers.onmove).not.toHaveBeenCalled();
    await fireEvent.keyDown(second, { key: "ArrowUp", altKey: true });
    expect(handlers.onmove).toHaveBeenLastCalledWith(1, 0);
    await fireEvent.keyDown(second, { key: "ArrowDown", altKey: true });
    expect(handlers.onmove).toHaveBeenLastCalledWith(1, 2);
  });

  it("moves an entry dragged onto another, and ignores a drag from elsewhere", async () => {
    const handlers = mount();
    await fireEvent.dragOver(rows()[2]);
    await fireEvent.drop(rows()[2]);
    expect(handlers.onmove).not.toHaveBeenCalled();
    await fireEvent.dragStart(rows()[0]);
    await fireEvent.dragOver(rows()[2]);
    await fireEvent.drop(rows()[2]);
    expect(handlers.onmove).toHaveBeenCalledWith(0, 2);
    // The drag is over: another drop does nothing.
    await fireEvent.drop(rows()[1]);
    expect(handlers.onmove).toHaveBeenCalledOnce();
  });

  it("asks which type to add when the entries can be of several", async () => {
    const handlers = mount({ variants: ["Damage", "Heal"] });
    const menu = screen.getByRole("combobox", { name: "Add effect" });
    await fireEvent.change(menu, { target: { value: "1" } });
    expect(handlers.onadd).toHaveBeenCalledWith(1);
    expect((menu as HTMLSelectElement).value).toBe("");
    expect(screen.queryByRole("button", { name: "Add effect" })).toBeNull();
  });

  it("says when the list is empty and still offers to add", () => {
    mount({ count: 0, sentences: {} });
    expect(screen.getByText("No effects yet.")).toBeTruthy();
    expect(screen.queryAllByRole("listitem")).toHaveLength(0);
    expect(screen.getByRole("button", { name: "Add effect" })).toBeTruthy();
  });
});
