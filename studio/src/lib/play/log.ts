import type { BattleView, EventView } from "./battle.svelte";

/** The events one command caused; the first group of a battle is its start. */
export type LogGroup = BattleView["log"][number];

/** A line of dialogue: who says it, and what. */
export interface DialogueLine {
  /** The name shown for the speaker; null when the line has none. */
  speaker: string | null;
  /** Id of the unit that speaks, if the speaker is one. */
  unit: string | null;
  text: string;
}

/** The lines the last command of the log made the battle say, in order. */
export function dialogueOf(log: LogGroup[]): DialogueLine[] {
  const last = log.at(-1);
  if (last === undefined) return [];
  return last.events
    .filter((event) => event.kind === "dialogue")
    .flatMap((event) => {
      const lines = event.data.lines;
      if (!Array.isArray(lines)) return [];
      return lines.map((line: Record<string, unknown>) => ({
        speaker: typeof line.speaker === "string" ? line.speaker : null,
        unit: typeof line.unit === "string" ? line.unit : null,
        text: String(line.text ?? ""),
      }));
    });
}

/** The turn of a unit, as a `turn_started` event tells it. */
export interface TurnInfo {
  /** Number of the turn, counted over the battle. */
  number: number;
  /** Id of the unit whose turn it is. */
  unit: string | null;
  extra: boolean;
}

/** The commands given in one turn; the start of the battle belongs to none. */
export interface TurnSection {
  turn: TurnInfo | null;
  groups: LogGroup[];
}

/**
 * Splits the log by turn. A command belongs to the turn that was in progress
 * when it was given, which is the one the last `turn_started` event before it
 * opened; the events of a command that end a turn and start the next stay in
 * the turn they end. The start of the battle is a section of its own.
 */
export function sectionsOf(log: LogGroup[]): TurnSection[] {
  const sections: TurnSection[] = [];
  let current: TurnInfo | null = null;
  for (const group of log) {
    const last = sections.at(-1);
    if (group.index === null) {
      sections.push({ turn: null, groups: [group] });
    } else if (
      last !== undefined &&
      last.turn !== null &&
      last.turn === current
    ) {
      last.groups.push(group);
    } else {
      sections.push({ turn: current, groups: [group] });
    }
    for (const event of group.events) {
      if (event.kind !== "turn_started") continue;
      current = {
        number: Number(event.data.battle_turns ?? 0),
        unit: event.subject,
        extra: event.data.extra === true,
      };
    }
  }
  return sections;
}

/** The cursor to go to to see the battle after a group's command. */
export function cursorAfter(group: LogGroup): number {
  return group.index === null ? 0 : group.index + 1;
}

/** What the log shows. */
export interface EventFilter {
  /** Whether the events that only tell what the engine did are shown. */
  logOnly: boolean;
  /** Shows only the events that this unit causes or suffers; null shows all. */
  unit: string | null;
  /** Shows only this kind of event; null shows all. */
  kind: string | null;
}

/** An event with the ones it caused through a reaction. */
export interface EventNode {
  event: EventView;
  children: EventNode[];
}

const REPORTS = new Set(["reaction_fired", "reaction_blocked"]);

/** The index of the event that an event is shown under, if there is one. */
function parentOf(
  event: EventView,
  byN: Map<number, EventView>,
): number | null {
  let parent: number | null = null;
  const triggered = event.data.event;
  if (REPORTS.has(event.kind) && typeof triggered === "number") {
    parent = triggered;
  } else if (event.reaction !== null) {
    const report = byN.get(event.reaction);
    const trigger = report?.data.event;
    parent = typeof trigger === "number" ? trigger : event.reaction;
  }
  // A cause comes before its effects: nothing else could be a parent.
  return parent !== null && parent < event.n && byN.has(parent) ? parent : null;
}

function shown(event: EventView, filter: EventFilter): boolean {
  return (
    (filter.logOnly || !event.log_only) &&
    (filter.unit === null ||
      event.cause === filter.unit ||
      event.subject === filter.unit) &&
    (filter.kind === null || event.kind === filter.kind)
  );
}

/**
 * Nests the events of a command: what a reaction does goes under the event
 * that set it off, next to the report of the reaction. An event that the
 * filter hides leaves its children in its place.
 */
export function nestEvents(
  events: EventView[],
  filter: EventFilter,
): EventNode[] {
  const byN = new Map(events.map((event) => [event.n, event]));
  const children = new Map<number | null, EventView[]>();
  for (const event of events) {
    const parent = parentOf(event, byN);
    children.set(parent, [...(children.get(parent) ?? []), event]);
  }
  const build = (parent: number | null): EventNode[] =>
    (children.get(parent) ?? []).flatMap((event) => {
      const below = build(event.n);
      return shown(event, filter) ? [{ event, children: below }] : below;
    });
  return build(null);
}

/** What an event says besides its text: who and the data, as label and value. */
export function detailsOf(event: EventView): [string, string][] {
  const rows: [string, unknown][] = [
    ["cause", event.cause],
    ["subject", event.subject],
    ...Object.entries(event.data),
    ["hit", event.hit],
  ];
  return rows
    .filter(([, value]) => value !== null && value !== undefined)
    .map(([key, value]) => [
      key,
      typeof value === "string" ? value : JSON.stringify(value),
    ]);
}
