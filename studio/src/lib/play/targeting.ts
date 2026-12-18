/**
 * What a chosen command shows on the board and what a click on it does.
 *
 * Everything comes from the server's `commands`: the cells a unit can reach,
 * the aims of each skill with their areas and recipients. This only picks from
 * those, so that the studio never decides what is legal.
 */
import type { Highlight } from "../board/Board.svelte";
import type { Cell } from "../board/geometry";
import type { BattleCommand, LegalCommands, StateView } from "./battle.svelte";

type AimOption = LegalCommands["skills"][number]["aims"][number];
/** A unit a skill would act on, and where it is hit from on a grid. */
export type Recipient = AimOption["recipients"][number];

/** What the user has chosen to do with the unit in turn, before the details. */
export type Choice =
  { kind: "move" } | { kind: "skill"; skill: string } | { kind: "facing" };

/** What the details are about: a unit of the battle, or a cell of its board. */
export type Selection =
  { kind: "unit"; unit: string } | { kind: "cell"; cell: Cell };

/** What the pointer or the keyboard is on: a cell of the board, or a unit of the list. */
export interface Hover {
  cell?: Cell | null;
  unit?: string | null;
}

/** What a choice and a hover come to. */
export interface Plan {
  /** Marks over the board: the reach, then the area and the path of what is hovered. */
  highlights: Highlight[];
  /**
   * What a click would carry out; null while nothing legal is hovered. A
   * skill with nothing to aim has its command without a hover, for the
   * preview and its Use button.
   */
  command: BattleCommand | null;
  /** Whether `command` is there because the hover is on a cell or a unit that is legal. */
  hovered: boolean;
  /** The units the hovered aim would act on. */
  recipients: Recipient[];
}

const sameCell = (a: Cell | null | undefined, b: Cell | null | undefined) =>
  !!a && !!b && a[0] === b[0] && a[1] === b[1];

function skillOf(commands: LegalCommands, choice: Choice | null) {
  return choice?.kind === "skill"
    ? commands.skills.find((skill) => skill.skill === choice.skill)
    : undefined;
}

/** The aims of the chosen skill; none if it cannot be used. */
function aimsOf(commands: LegalCommands, choice: Choice | null): AimOption[] {
  const skill = skillOf(commands, choice);
  return skill && skill.problem === null ? skill.aims : [];
}

/** The cells the choice can be carried out on: where a move ends, or the cells to aim at. */
export function reachOf(
  commands: LegalCommands,
  choice: Choice | null,
): Cell[] {
  if (choice?.kind === "move") {
    return commands.moves.flatMap(({ path }) => path.slice(-1));
  }
  return aimsOf(commands, choice).flatMap(({ aim }) => (aim ? [aim] : []));
}

/** The units the chosen skill can be aimed at, on a battle without a grid. */
export function aimedUnits(
  commands: LegalCommands,
  choice: Choice | null,
): string[] {
  return aimsOf(commands, choice).flatMap(({ target }) =>
    target ? [target] : [],
  );
}

/** Whether the chosen skill has nothing to aim: the one choice is to use it. */
export function isAimless(
  commands: LegalCommands,
  choice: Choice | null,
): boolean {
  const aims = aimsOf(commands, choice);
  return aims.length === 1 && aims[0].aim === null && aims[0].target === null;
}

/**
 * Tells what the choice shows and what a click would do.
 *
 * Args:
 *     commands: What the unit in turn can do now.
 *     choice: What the user chose; none, or the facing, plans nothing.
 *     unit: Id of the unit in turn, who carries the command out.
 *     hover: What the pointer or the cursor is on.
 */
export function planOf(
  commands: LegalCommands,
  choice: Choice | null,
  unit: string,
  hover: Hover,
): Plan {
  const plan: Plan = {
    highlights: [],
    command: null,
    hovered: false,
    recipients: [],
  };
  if (choice?.kind === "move") {
    const reach = reachOf(commands, choice);
    if (reach.length > 0) plan.highlights.push({ cells: reach, kind: "reach" });
    const option = commands.moves.find(({ path }) =>
      sameCell(path.at(-1), hover.cell),
    );
    if (option) {
      plan.highlights.push({ cells: option.path, kind: "selection" });
      plan.command = { type: "move", unit, path: option.path };
      plan.hovered = true;
    }
    return plan;
  }
  const skill = skillOf(commands, choice);
  if (!skill || skill.problem !== null) return plan;
  const reach = reachOf(commands, choice);
  if (reach.length > 0) plan.highlights.push({ cells: reach, kind: "reach" });
  const aimless = isAimless(commands, choice);
  const aim = aimless
    ? skill.aims[0]
    : skill.aims.find((option) =>
        option.aim
          ? sameCell(option.aim, hover.cell)
          : option.target !== null && option.target === hover.unit,
      );
  if (!aim) return plan;
  if (aim.aim) {
    plan.highlights.push(
      { cells: aim.area, kind: "area" },
      { cells: [aim.aim], kind: "selection" },
    );
  }
  plan.recipients = aim.recipients;
  plan.hovered = !aimless;
  plan.command = {
    type: "skill",
    unit,
    skill: skill.skill,
    ...(aim.aim ? { aim: aim.aim } : {}),
    ...(aim.target ? { target: aim.target } : {}),
  };
  return plan;
}

/** The unit standing on a cell, if there is one: the last one drawn there. */
export function unitAt(
  units: StateView["units"],
  cell: Cell,
): StateView["units"][number] | undefined {
  return units.findLast((unit) => sameCell(unit.position, cell));
}
