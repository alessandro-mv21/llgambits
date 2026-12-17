// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import { kindSchemas } from "../../content/schemas";
import Form from "../Form.svelte";

interface Status {
  reactions: { condition: unknown }[];
}

const status = {
  format: 2,
  id: "thorns",
  name: "Thorns",
  reactions: [
    {
      trigger: { event: "damage" },
      condition: {
        all: [
          { has_status: "poison", of: "bearer" },
          { not: { unit_state: "ko", of: "cause" } },
        ],
      },
      effects: [
        { effect: { type: "heal", amount: { base: 1 } }, to: "bearer" },
      ],
    },
  ],
};

function mount(condition: unknown = status.reactions[0].condition) {
  const onchange = vi.fn();
  const value = {
    ...status,
    reactions: [{ ...status.reactions[0], condition }],
  };
  render(Form, {
    schema: kindSchemas.statuses,
    value,
    onchange,
    hidden: ["format", "id"],
    choices: { statuses: [{ id: "poison", label: "Poison" }] },
  });
  return onchange;
}

function lastCondition(onchange: ReturnType<typeof vi.fn>): unknown {
  const calls = onchange.mock.calls;
  return (calls[calls.length - 1][0] as Status).reactions[0].condition;
}

describe("ConditionBuilder", () => {
  it("shows a group row with its nested rows, indented", () => {
    mount();
    const type = screen.getByLabelText("Condition type") as HTMLSelectElement;
    expect(type.selectedOptions[0].textContent).toBe("All");
    const rows = document.querySelectorAll(".nested > .row");
    expect(rows).toHaveLength(2);
    expect(screen.getByLabelText("Has status")).toBeTruthy();
    // The negated row holds its own condition, one level further in.
    const not = screen.getByLabelText("Condition 2 type") as HTMLSelectElement;
    expect(not.selectedOptions[0].textContent).toBe("Not");
    expect(rows[1].querySelector(".nested")).not.toBeNull();
  });

  it("adds a nested any-group", async () => {
    const onchange = mount();
    await fireEvent.click(
      screen.getByRole("button", { name: "Add any group to Condition" }),
    );
    expect(lastCondition(onchange)).toEqual({
      all: [...status.reactions[0].condition.all, { any: [] }],
    });
  });

  it("adds a condition and an all group", async () => {
    const onchange = mount({ any: [] });
    await fireEvent.click(
      screen.getByRole("button", { name: "Add condition to Condition" }),
    );
    expect(lastCondition(onchange)).toMatchObject({
      any: [{ compare: { quantity: "hp" }, op: expect.any(String) }],
    });
    await fireEvent.click(
      screen.getByRole("button", { name: "Add all group to Condition" }),
    );
    expect(lastCondition(onchange)).toEqual({ any: [{ all: [] }] });
  });

  it("removes a row and keeps the others", async () => {
    const onchange = mount();
    await fireEvent.click(
      screen.getByRole("button", { name: "Remove Condition 1" }),
    );
    expect(lastCondition(onchange)).toEqual({
      all: [status.reactions[0].condition.all[1]],
    });
  });

  it("changes the kind of a row to a blank one, but keeps what an all or an any group holds", async () => {
    const onchange = mount();
    await fireEvent.change(screen.getByLabelText("Condition type"), {
      target: { value: "1" },
    });
    expect(lastCondition(onchange)).toEqual({
      any: status.reactions[0].condition.all,
    });
    await fireEvent.change(screen.getByLabelText("Condition 1 type"), {
      target: { value: "3" },
    });
    expect(
      ((lastCondition(onchange) as { all: unknown[] }).all ?? [])[0],
    ).toMatchObject({ compare: { quantity: "hp" } });
  });

  it("says what an empty group means", () => {
    mount({ all: [] });
    expect(screen.getByText("No conditions: it always holds.")).toBeTruthy();
    cleanup();
    mount({ any: [] });
    expect(screen.getByText("No conditions: it never holds.")).toBeTruthy();
  });

  it("marks each row with its path in the definition", () => {
    mount();
    const rows = [...document.querySelectorAll("[data-path]")].map((e) =>
      e.getAttribute("data-path"),
    );
    expect(rows).toContain("reactions[0].condition.all[0]");
    expect(rows).toContain("reactions[0].condition.all[1].not");
  });
});
