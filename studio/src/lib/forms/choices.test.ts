import { describe, expect, it } from "vitest";
import { choicesFromLibrary, referenceChoices } from "./choices";

describe("choicesFromLibrary", () => {
  it("lists the entries by kind, named by their name or their id", () => {
    expect(
      choicesFromLibrary([
        { kind: "skills", id: "fireball", name: "Fireball" },
        { kind: "skills", id: "slash", name: null },
        { kind: "elements", id: "fire", name: "Fire" },
      ]),
    ).toEqual({
      skills: [
        { id: "fireball", label: "Fireball" },
        { id: "slash", label: "slash" },
      ],
      elements: [{ id: "fire", label: "Fire" }],
    });
  });
});

describe("referenceChoices", () => {
  it("gives what was given for a kind of content, and nothing otherwise", () => {
    const skills = [{ id: "slash", label: "Slash" }];
    expect(referenceChoices("skills", { skills })).toEqual(skills);
    expect(referenceChoices("statuses", { skills })).toEqual([]);
    expect(referenceChoices("variables", {})).toEqual([]);
  });

  it("adds the roles to the units of the scenario for who", () => {
    const unit = [{ id: "hero", label: "Hero" }];
    expect(referenceChoices("who", { unit }).map((c) => c.id)).toEqual([
      "bearer",
      "other",
      "cause",
      "subject",
      "hero",
    ]);
    expect(referenceChoices("who", {}).map((c) => c.id)).toHaveLength(4);
  });

  it("adds the base statistics and a resistance for each element for stats", () => {
    const ids = referenceChoices("stats", {
      elements: [{ id: "fire", label: "Fire" }],
    }).map((c) => c.id);
    expect(ids).toEqual([
      "max_hp",
      "attack",
      "defence",
      "speed",
      "movement_range",
      "jump",
      "dodge_chance",
      "crit_chance",
      "outgoing_damage",
      "incoming_damage",
      "resistance.fire",
    ]);
  });
});
