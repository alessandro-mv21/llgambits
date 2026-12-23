// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/svelte";
import { describe, expect, it, vi } from "vitest";
import { kindSchemas } from "../../content/schemas";
import Form from "../Form.svelte";

interface Status {
  reactions: { trigger: Record<string, unknown> }[];
}

function status(trigger: Record<string, unknown>) {
  return {
    format: 2,
    id: "thorns",
    name: "Thorns",
    reactions: [
      {
        trigger,
        effects: [
          { effect: { type: "heal", amount: { base: 1 } }, to: "bearer" },
        ],
      },
    ],
  };
}

function mount(trigger: Record<string, unknown>) {
  const onchange = vi.fn();
  const view = render(Form, {
    schema: kindSchemas.statuses,
    value: status(trigger),
    onchange,
    hidden: ["format", "id"],
    choices: {
      unit: [{ id: "goblin", label: "Goblin" }],
      skills: [{ id: "slash", label: "Slash" }],
    },
  });
  return Object.assign(onchange, { view });
}

function lastTrigger(onchange: ReturnType<typeof vi.fn>) {
  const calls = onchange.mock.calls;
  return (calls[calls.length - 1][0] as Status).reactions[0].trigger;
}

describe("TriggerPicker", () => {
  it("groups the events by what they are about, with Any event first", () => {
    mount({ event: "damage" });
    const select = screen.getByLabelText("Event") as HTMLSelectElement;
    expect(
      [...select.querySelectorAll("optgroup")].map((g) => g.label),
    ).toEqual([
      "Turns",
      "Skills",
      "Hits",
      "HP",
      "Statuses",
      "Zones",
      "Resources",
      "Battle",
    ]);
    expect(select.selectedOptions[0].textContent).toBe("Damage");
    expect(select.options[0].textContent).toBe("Any event");
  });

  it("shows `outcome` only for hit_concluded", () => {
    mount({ event: "hit_concluded" });
    expect(screen.getByLabelText("Outcome")).toBeTruthy();
    expect(screen.getByLabelText("Skill")).toBeTruthy();
    expect(screen.queryByLabelText("Recipient")).toBeNull();
  });

  it("shows `recipient` only for skill_used, and no filter an event does not take", () => {
    mount({ event: "skill_used" });
    expect(screen.getByLabelText("Recipient")).toBeTruthy();
    expect(screen.queryByLabelText("Outcome")).toBeNull();
    expect(screen.queryByLabelText("Resource")).toBeNull();
  });

  it("says when an event takes no filter", () => {
    mount({ event: "battle_started" });
    expect(screen.getByText("This event takes no filters.")).toBeTruthy();
  });

  it("drops the fields the new event does not take, and says so", async () => {
    const onchange = mount({
      event: "skill_used",
      recipient: { unit: "goblin" },
      skill: "slash",
      role: "any",
    });
    await fireEvent.change(screen.getByLabelText("Event"), {
      target: { value: "damage" },
    });
    expect(lastTrigger(onchange)).toEqual({
      event: "damage",
      skill: "slash",
      role: "any",
    });
    // The form hands the change back as the new value.
    await onchange.view.rerender({ value: onchange.mock.calls[0][0] });
    expect(screen.queryByLabelText("Recipient")).toBeNull();
    expect(screen.getByRole("status").textContent).toContain(
      "Removed Recipient: Damage does not take it.",
    );
  });

  it("drops without a word what said nothing", async () => {
    const onchange = mount({ event: "skill_used", recipient: null });
    await fireEvent.change(screen.getByLabelText("Event"), {
      target: { value: "hit_dealt" },
    });
    expect(lastTrigger(onchange)).toEqual({ event: "hit_dealt" });
    expect(screen.getByRole("status").textContent).toBe("");
  });

  it("writes a filter next to the event", async () => {
    const onchange = mount({ event: "skill_used" });
    await fireEvent.change(screen.getByLabelText("Skill"), {
      target: { value: "slash" },
    });
    expect(lastTrigger(onchange)).toEqual({
      event: "skill_used",
      skill: "slash",
    });
  });

  it("marks the field of the event with its path", () => {
    mount({ event: "damage" });
    expect(
      document.querySelector('[data-path="reactions[0].trigger.event"]'),
    ).not.toBeNull();
  });
});
