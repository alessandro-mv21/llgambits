import { describe, expect, it } from "vitest";
import { legalCommands } from "./battle.fixture";
import { aimedUnits, planOf, reachOf, type Choice } from "./targeting";

const commands = legalCommands();
const move: Choice = { kind: "move" };
const strike: Choice = { kind: "skill", skill: "strike" };
const fireball: Choice = { kind: "skill", skill: "fireball" };

describe("reachOf", () => {
  it("is the cell each path ends on, for a move", () => {
    expect(reachOf(commands, move)).toEqual([
      [1, 1],
      [2, 1],
    ]);
  });

  it("is the cell of each aim, for a skill", () => {
    expect(reachOf(commands, strike)).toEqual([
      [1, 1],
      [3, 1],
    ]);
  });

  it("is nothing for a skill that cannot be used, an unknown one, or no choice", () => {
    expect(reachOf(commands, fireball)).toEqual([]);
    expect(reachOf(commands, { kind: "skill", skill: "nothing" })).toEqual([]);
    expect(reachOf(commands, null)).toEqual([]);
    expect(reachOf(commands, { kind: "facing" })).toEqual([]);
  });
});

describe("planOf for a move", () => {
  it("marks the reach, and nothing to do for a cell outside it", () => {
    const plan = planOf(commands, move, "knight", { cell: [0, 0] });
    expect(plan.highlights).toEqual([
      {
        cells: [
          [1, 1],
          [2, 1],
        ],
        kind: "reach",
      },
    ]);
    expect(plan.command).toBeNull();
  });

  it("shows the path to a hovered cell, and the move to carry out", () => {
    const plan = planOf(commands, move, "knight", { cell: [2, 1] });
    expect(plan.highlights.at(-1)).toEqual({
      cells: [
        [0, 1],
        [1, 1],
        [2, 1],
      ],
      kind: "selection",
    });
    expect(plan.command).toEqual({
      type: "move",
      unit: "knight",
      path: [
        [0, 1],
        [1, 1],
        [2, 1],
      ],
    });
  });
});

describe("planOf for a skill", () => {
  it("marks the aims as reach, and has nothing to do before one is hovered", () => {
    const plan = planOf(commands, strike, "knight", {});
    expect(plan.highlights).toEqual([
      {
        cells: [
          [1, 1],
          [3, 1],
        ],
        kind: "reach",
      },
    ]);
    expect(plan.command).toBeNull();
    expect(plan.recipients).toEqual([]);
  });

  it("shows the area and the recipients of a hovered aim, and the skill to use", () => {
    const plan = planOf(commands, strike, "knight", { cell: [3, 1] });
    expect(plan.highlights.map((h) => h.kind)).toEqual([
      "reach",
      "area",
      "selection",
    ]);
    expect(plan.highlights[1].cells).toEqual([
      [3, 1],
      [3, 0],
    ]);
    expect(plan.recipients).toEqual([{ unit: "goblin", direction: "back" }]);
    expect(plan.command).toEqual({
      type: "skill",
      unit: "knight",
      skill: "strike",
      aim: [3, 1],
    });
  });

  it("does nothing for a cell that is not an aim", () => {
    const plan = planOf(commands, strike, "knight", { cell: [2, 2] });
    expect(plan.command).toBeNull();
    expect(plan.highlights).toHaveLength(1);
  });

  it("marks nothing for a skill that cannot be used", () => {
    const plan = planOf(commands, fireball, "knight", { cell: [3, 1] });
    expect(plan.highlights).toEqual([]);
    expect(plan.command).toBeNull();
  });

  it("aims at a unit when there is no grid", () => {
    const gridless = legalCommands({
      moves: [],
      skills: [
        {
          skill: "strike",
          name: "Strike",
          summary: "",
          description: "",
          problem: null,
          aims: [
            {
              aim: null,
              target: "goblin",
              area: [],
              recipients: [{ unit: "goblin", direction: null }],
            },
          ],
        },
      ],
      end_turn: [null],
    });
    expect(aimedUnits(gridless, strike)).toEqual(["goblin"]);
    const plan = planOf(gridless, strike, "knight", { unit: "goblin" });
    expect(plan.highlights).toEqual([]);
    expect(plan.command).toEqual({
      type: "skill",
      unit: "knight",
      skill: "strike",
      target: "goblin",
    });
    expect(
      planOf(gridless, strike, "knight", { unit: "knight" }).command,
    ).toBeNull();
  });

  it("is already aimed when the skill has no aim to choose", () => {
    const all = legalCommands({
      skills: [
        {
          skill: "roar",
          name: "Roar",
          summary: "",
          description: "",
          problem: null,
          aims: [
            {
              aim: null,
              target: null,
              area: [],
              recipients: [{ unit: "goblin", direction: null }],
            },
          ],
        },
      ],
    });
    const plan = planOf(all, { kind: "skill", skill: "roar" }, "knight", {});
    expect(plan.command).toEqual({
      type: "skill",
      unit: "knight",
      skill: "roar",
    });
    expect(plan.recipients).toHaveLength(1);
    expect(plan.hovered).toBe(false);
  });

  it("is hovered only for an aim the hover is on", () => {
    expect(planOf(commands, strike, "knight", { cell: [3, 1] }).hovered).toBe(
      true,
    );
    expect(planOf(commands, strike, "knight", { cell: [2, 2] }).hovered).toBe(
      false,
    );
    expect(planOf(commands, move, "knight", { cell: [2, 1] }).hovered).toBe(
      true,
    );
  });
});

describe("planOf without a choice", () => {
  it("does nothing", () => {
    for (const choice of [null, { kind: "facing" } as Choice]) {
      expect(planOf(commands, choice, "knight", { cell: [1, 1] })).toEqual({
        highlights: [],
        command: null,
        hovered: false,
        recipients: [],
      });
    }
  });
});
