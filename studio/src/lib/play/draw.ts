import type {
  ResolvedBadge,
  ResolvedToken,
  TokenBadge,
  TokenHp,
  TokenResource,
} from "../presentation/look";
import type { BattleView, StatusView, UnitInBattle } from "./battle.svelte";

/** How the looks of the project are asked for. */
export interface Looks {
  token(unit: UnitInBattle): ResolvedToken;
  badge(status: StatusView): ResolvedBadge;
}

/** A unit of the battle with everything a token and a list row draw of it. */
export interface DrawnUnit {
  unit: UnitInBattle;
  look: ResolvedToken;
  /** What a screen reader says of it: "Goblin, opponent, charging Fireball". */
  label: string;
  hp: TokenHp;
  /** One for each resource of the unit, in the order of its model. */
  resources: TokenResource[];
  /** One for each status of the unit, in the same order. */
  badges: TokenBadge[];
  ko: boolean;
  charging: boolean;
  /** Whether it is the unit whose turn it is. */
  active: boolean;
}

/** The units of a battle as the board and the list draw them, in the battle's order. */
export function drawUnits(view: BattleView, looks: Looks): DrawnUnit[] {
  const turn = view.state.turn?.unit;
  return view.state.units.map((unit) => {
    const ko = unit.status === "ko";
    return {
      unit,
      look: looks.token(unit),
      label: [
        `${unit.name}, ${unit.team}`,
        ko ? "KO" : null,
        unit.charging ? `charging ${unit.charging.name}` : null,
      ]
        .filter((part) => part !== null)
        .join(", "),
      hp: { value: unit.hp, max: unit.max_hp },
      resources: Object.values(unit.resources),
      badges: unit.statuses.map((status) => ({
        look: looks.badge(status),
        count: status.charges,
        label: status.name,
      })),
      ko,
      charging: unit.charging !== null,
      active: unit.id === turn,
    };
  });
}
