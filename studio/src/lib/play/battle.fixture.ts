import type { BattleView, UnitInBattle } from "./battle.svelte";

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
    ...over,
  };
}
