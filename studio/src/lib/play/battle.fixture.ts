import type {
  BattleView,
  EventView,
  LegalCommands,
  UnitInBattle,
} from "./battle.svelte";
import type { LogGroup } from "./log";

/** An event of the log: a plain damage event unless `over` says otherwise. */
export function eventView(n: number, over: Partial<EventView> = {}): EventView {
  return {
    n,
    kind: "damage",
    text: `Event ${n}`,
    cause: null,
    subject: null,
    reaction: null,
    log_only: false,
    data: {},
    hit: null,
    ...over,
  };
}

/** A `turn_started` event: the turn of a unit begins. */
export function turnStarted(n: number, turn: number, unit: string): EventView {
  return eventView(n, {
    kind: "turn_started",
    subject: unit,
    data: { battle_turns: turn, extra: false },
  });
}

/** The events of one command; `index` null makes the start of the battle. */
export function logGroup(
  index: number | null,
  events: EventView[],
  label = index === null ? "Start" : `Command ${index}`,
): LogGroup {
  return { index, label, unit: index === null ? null : "knight", events };
}

/** A unit of a battle: a player's knight at full health unless `over` says otherwise. */
export function unitInBattle(over: Partial<UnitInBattle> = {}): UnitInBattle {
  return {
    id: "knight",
    name: "Iron Knight",
    team: "player",
    model: "fighter",
    position: [0, 1],
    facing: "right",
    hp: 40,
    max_hp: 40,
    status: "on_field",
    resources: {},
    statuses: [],
    charging: null,
    skills: [],
    passives: [],
    ...over,
  };
}

/**
 * A battle at its start on a 4x3 board: the knight, whose turn it is, and a
 * goblin that is burning (3 charges) and charging a fireball.
 */
export function battleView(over: Partial<BattleView> = {}): BattleView {
  return {
    id: "b1",
    scenario: "close_quarters",
    seed: 7,
    controllers: { player: "manual", opponent: "basic" },
    cursor: 0,
    total: 0,
    due: "manual",
    state: {
      board: { width: 4, height: 3 },
      units: [
        unitInBattle({ resources: { ap: { value: 2, max: 3 } } }),
        unitInBattle({
          id: "goblin",
          name: "Goblin",
          team: "opponent",
          model: "goblin",
          position: [3, 1],
          facing: "left",
          hp: 12,
          max_hp: 20,
          statuses: [
            {
              status: "burn",
              name: "Burn",
              summary: "A temporary condition with 1 reaction.",
              description: "Loses 2 HP at the start of each turn.",
              turns: 3,
              charges: 2,
              source: null,
            },
          ],
          charging: { skill: "fireball", name: "Fireball" },
        }),
      ],
      zones: [],
      turn: {
        unit: "knight",
        number: 1,
        extra: false,
        moved: false,
        acted: false,
      },
      battle_turns: 1,
      turn_limit: 100,
      objectives: [],
      variables: {},
      outcome: null,
    },
    forecast: [
      { key: "goblin", unit: "goblin", charge_skill: null },
      { key: "charge:2", unit: "goblin", charge_skill: "fireball" },
      { key: "knight", unit: "knight", charge_skill: null },
    ],
    commands: { moves: [], skills: [], end_turn: [] },
    stale: false,
    log: [],
    origin: null,
    ...over,
  };
}

/**
 * What the knight can do in `battleView`'s battle: walk to (1, 1) or (2, 1),
 * strike (1, 1) or the goblin's cell, not cast the fireball for want of
 * action points, and end the turn facing any way.
 */
export function legalCommands(
  over: Partial<LegalCommands> = {},
): LegalCommands {
  return {
    moves: [
      {
        path: [
          [0, 1],
          [1, 1],
        ],
      },
      {
        path: [
          [0, 1],
          [1, 1],
          [2, 1],
        ],
      },
    ],
    skills: [
      {
        skill: "strike",
        name: "Strike",
        summary:
          "Deals physical damage at 100% of attack to an enemy within 1 cell.",
        description: "",
        problem: null,
        aims: [
          { aim: [1, 1], target: null, area: [[1, 1]], recipients: [] },
          {
            aim: [3, 1],
            target: null,
            area: [
              [3, 1],
              [3, 0],
            ],
            recipients: [{ unit: "goblin", direction: "back" }],
          },
        ],
      },
      {
        skill: "fireball",
        name: "Fireball",
        summary: "",
        description: "",
        problem: "Not enough AP",
        aims: [],
      },
    ],
    end_turn: ["right", "up", "down", "left"],
    ...over,
  };
}
