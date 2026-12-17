// @vitest-environment jsdom
import { fireEvent, render, screen, within } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import { kindSchemas } from "../content/schemas";
import Form from "./Form.svelte";
import { describe as shapeOf, link } from "./schema";

const skill = {
  format: 2,
  id: "poison_dart",
  name: "Poison dart",
  max_distance: 4,
  effects: [
    {
      effect: { type: "apply_status", status: "poison", turns: 3 },
      sides: ["enemy"],
    },
  ],
};

const choices = {
  statuses: [
    { id: "poison", label: "Poison" },
    { id: "haste", label: "Haste" },
  ],
  resources: [{ id: "ap", label: "Action points" }],
  elements: [{ id: "fire", label: "Fire" }],
};

function mount(props: Partial<Parameters<typeof render<typeof Form>>[1]> = {}) {
  const onchange = vi.fn();
  render(Form, {
    schema: kindSchemas.skills,
    value: skill,
    onchange,
    choices,
    hidden: ["format", "id"],
    ...props,
  });
  return onchange;
}

function lastChange<T = typeof skill>(onchange: ReturnType<typeof vi.fn>): T {
  return onchange.mock.calls[onchange.mock.calls.length - 1][0];
}

describe("Form", () => {
  it("shows the title, the help and the unit of a field", () => {
    mount();
    expect(screen.getByLabelText("Max distance")).toBeTruthy();
    expect(
      screen.getByText(
        "Farthest cell it can be aimed at, in steps from its user.",
      ),
    ).toBeTruthy();
    const field = screen.getByLabelText("Max distance").closest(".field");
    expect(within(field as HTMLElement).getByText("cells")).toBeTruthy();
  });

  it("leaves out the hidden properties", () => {
    mount();
    expect(screen.queryByLabelText("Format")).toBeNull();
    expect(screen.queryByLabelText("Id")).toBeNull();
    expect(screen.getByLabelText("Name")).toBeTruthy();
  });

  it("writes a typed number without changing the rest", async () => {
    const onchange = mount();
    await fireEvent.input(screen.getByLabelText("Max distance"), {
      target: { value: "6" },
    });
    expect(lastChange(onchange)).toEqual({ ...skill, max_distance: 6 });
    expect(lastChange(onchange).effects).toBe(skill.effects);
  });

  it("does not write what is not a whole number, and says so", async () => {
    const onchange = mount();
    await fireEvent.input(screen.getByLabelText("Max distance"), {
      target: { value: "4.5" },
    });
    expect(onchange).not.toHaveBeenCalled();
    expect(screen.getByText("Enter a whole number.")).toBeTruthy();
  });

  it("clears a nullable number to null", async () => {
    const onchange = mount();
    await fireEvent.click(screen.getByRole("button", { name: "Clear Turns" }));
    expect(lastChange(onchange).effects[0].effect).toEqual({
      type: "apply_status",
      status: "poison",
      turns: null,
    });
    expect(screen.getByLabelText("Turns")).toBeTruthy();
  });

  it("writes null when the text of a nullable number is erased", async () => {
    const onchange = mount();
    await fireEvent.input(screen.getByLabelText("Turns"), {
      target: { value: "" },
    });
    expect(lastChange(onchange).effects[0].effect).toMatchObject({
      turns: null,
    });
  });

  it("lists what a reference can point to and marks an unknown value", () => {
    mount({
      value: {
        ...skill,
        effects: [
          { effect: { type: "apply_status", status: "gone", turns: 1 } },
        ],
      },
    });
    const select = screen.getByLabelText("Status") as HTMLSelectElement;
    const options = [...select.options].map((option) => option.textContent);
    expect(options).toEqual(["gone (unknown)", "Poison", "Haste"]);
    expect(select.value).toBe("gone");
  });

  it("writes the id of the reference chosen", async () => {
    const onchange = mount();
    await fireEvent.change(screen.getByLabelText("Status"), {
      target: { value: "haste" },
    });
    expect(lastChange(onchange).effects[0].effect).toMatchObject({
      status: "haste",
    });
  });

  it("switches the variant of a union to a blank one", async () => {
    const onchange = mount();
    const select = screen.getByLabelText("Effect type") as HTMLSelectElement;
    expect(select.selectedOptions[0].textContent).toBe("Apply status");
    await fireEvent.change(select, { target: { value: "0" } });
    expect(lastChange(onchange).effects[0].effect).toEqual({ type: "damage" });
  });

  it("shows the problems of the engine under their field", () => {
    mount({
      problems: {
        "effects[0].effect.status": ["No status with the id gone."],
        "": ["The skill cannot be used."],
      },
    });
    const field = screen.getByLabelText("Status").closest(".field");
    expect(
      within(field as HTMLElement).getByText("No status with the id gone."),
    ).toBeTruthy();
    expect(screen.getByLabelText("Status").getAttribute("aria-invalid")).toBe(
      "true",
    );
    expect(screen.getByText("The skill cannot be used.")).toBeTruthy();
  });

  it("adds, moves and removes the items of a list", async () => {
    const onchange = mount();
    await fireEvent.click(
      screen.getByRole("button", { name: "Add to Effects" }),
    );
    const added = lastChange(onchange).effects;
    expect(added).toHaveLength(2);
    expect(added[1]).toEqual({ effect: { type: "damage" } });
    expect(added[0]).toBe(skill.effects[0]);
    onchange.mockClear();
    await fireEvent.click(
      screen.getByRole("button", { name: "Remove Effects 1" }),
    );
    expect(lastChange(onchange).effects).toEqual([]);
  });

  it("adds a key to a map of references, only of what is not there yet", async () => {
    const onchange = mount({
      schema: kindSchemas.units,
      value: { stats: { max_hp: 10, resistances: { fire: 50 } } },
      hidden: [],
    });
    expect(screen.getByLabelText("Fire")).toBeTruthy();
    const add = screen.getByLabelText(
      "Add to Resistances",
    ) as HTMLSelectElement;
    expect([...add.options].map((o) => o.textContent)).toEqual([
      "Nothing left to add",
    ]);
    await fireEvent.input(screen.getByLabelText("Fire"), {
      target: { value: "-25" },
    });
    expect(lastChange<{ stats: unknown }>(onchange).stats).toMatchObject({
      resistances: { fire: -25 },
    });
  });

  it("sets a nullable object that is not set", async () => {
    const onchange = mount({
      schema: kindSchemas.scenarios,
      value: { name: "Duel", units: [] },
      hidden: [],
    });
    await fireEvent.click(screen.getByRole("button", { name: "Set Board" }));
    expect(lastChange(onchange)).toMatchObject({
      board: { width: 1, height: 1 },
    });
  });

  it("edits a part of a definition: a recursive union of conditions", async () => {
    const entry = shapeOf(link(kindSchemas.skills).properties!.effects);
    if (entry.kind !== "list") throw new Error("not a list");
    const item = shapeOf(entry.item);
    if (item.kind !== "object") throw new Error("not an object");
    const condition = shapeOf(item.properties.if);
    if (condition.kind !== "nullable") throw new Error("not nullable");
    const value = { all: [{ has_status: "poison", of: "other" }] };
    const onchange = mount({ schema: condition.inner, value, hidden: [] });
    expect(screen.getByLabelText("If type")).toBeTruthy();
    expect(screen.getByLabelText("Has status")).toBeTruthy();
    await fireEvent.click(
      screen.getByRole("button", { name: "Add condition to If" }),
    );
    expect(lastChange<typeof value>(onchange).all).toHaveLength(2);
  });
});
