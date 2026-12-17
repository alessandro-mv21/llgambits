// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import { kindSchemas } from "../../content/schemas";
import Form from "../Form.svelte";

interface Skill {
  effects: Record<string, unknown>[];
}

const heal = { type: "heal", amount: { base: 1 } };

function skill(entry: Record<string, unknown>) {
  return {
    format: 2,
    id: "mend",
    name: "Mend",
    max_distance: 2,
    effects: [{ effect: heal, ...entry }],
  };
}

function mount(entry: Record<string, unknown>, problems = {}) {
  const onchange = vi.fn();
  const view = render(Form, {
    schema: kindSchemas.skills,
    value: skill(entry),
    onchange,
    problems,
    hidden: ["format", "id"],
  });
  return Object.assign(onchange, { view });
}

function lastEntry(onchange: ReturnType<typeof vi.fn>) {
  const calls = onchange.mock.calls;
  return (calls[calls.length - 1][0] as Skill).effects[0];
}

function toggle(name: string): HTMLElement {
  return screen.getByRole("button", { name });
}

describe("Recipients", () => {
  it("shows the sides as toggles, pressed for those chosen", () => {
    mount({ sides: ["ally", "self"] });
    expect(toggle("Self").getAttribute("aria-pressed")).toBe("true");
    expect(toggle("Ally").getAttribute("aria-pressed")).toBe("true");
    expect(toggle("Enemy").getAttribute("aria-pressed")).toBe("false");
  });

  it("writes the sides in the order of the schema", async () => {
    const onchange = mount({ sides: ["enemy"] });
    await fireEvent.click(toggle("Self"));
    expect(lastEntry(onchange)).toEqual({
      effect: heal,
      sides: ["self", "enemy"],
    });
    await fireEvent.click(toggle("Ally"));
    expect(lastEntry(onchange).sides).toEqual(["ally", "enemy"]);
  });

  it("turns a side off, down to none", async () => {
    const onchange = mount({ sides: ["enemy"] });
    await fireEvent.click(toggle("Enemy"));
    expect(lastEntry(onchange)).toEqual({ effect: heal, sides: [] });
  });

  it("chooses whether the units have to be alive", async () => {
    const onchange = mount({ sides: ["ally"] });
    expect(toggle("Alive only").getAttribute("aria-pressed")).toBe("true");
    await fireEvent.click(toggle("Alive or KO"));
    expect(lastEntry(onchange)).toEqual({
      effect: heal,
      sides: ["ally"],
      alive: false,
    });
  });

  it("offers the recipients the schema allows", () => {
    mount({ sides: ["ally"] });
    const to = screen.getByLabelText("To") as HTMLSelectElement;
    expect([...to.options].map((o) => o.value)).toEqual([
      "units",
      "cells",
      "user",
    ]);
    expect(to.value).toBe("units");
  });

  it("drops the sides and alive for another recipient, and says so", async () => {
    const onchange = mount({ sides: ["ally"], alive: false });
    await fireEvent.change(screen.getByLabelText("To"), {
      target: { value: "user" },
    });
    expect(lastEntry(onchange)).toEqual({ effect: heal, to: "user" });
    // The form hands the change back as the new value.
    await onchange.view.rerender({ value: onchange.mock.calls[0][0] });
    expect(screen.queryByRole("button", { name: "Self" })).toBeNull();
    expect(screen.getByRole("status").textContent).toContain(
      "Sides and Alive are only for units: removed.",
    );
  });

  it("shows no sides for an effect on the user", () => {
    mount({ to: "user" });
    expect(screen.queryByRole("button", { name: "Self" })).toBeNull();
    expect(screen.queryByText("Alive only")).toBeNull();
  });

  it("shows the problems of the engine under their field", () => {
    mount(
      { sides: [] },
      { "effects[0].sides": ["to=units needs at least one of sides"] },
    );
    expect(
      screen.getByText("to=units needs at least one of sides"),
    ).toBeTruthy();
    expect(
      document.querySelector('[data-path="effects[0].sides"]'),
    ).not.toBeNull();
  });
});
