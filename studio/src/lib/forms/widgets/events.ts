import { humanize } from "../schema";

/** What the picker calls the event that matches every other one. */
const ANY = "any";

/**
 * The events a trigger can listen to, in the studio's own groups (the engine
 * docs list the events flat, in `docs/engine/events-and-reactions.md`). `any`
 * stands apart.
 */
export const EVENT_GROUPS: readonly {
  label: string;
  events: readonly string[];
}[] = [
  {
    label: "Turns",
    events: [
      "turn_started",
      "turn_skipped",
      "turn_closing",
      "turn_ended",
      "unit_turned",
      "step",
      "extra_turn",
      "readiness_changed",
    ],
  },
  {
    label: "Skills",
    events: ["skill_used", "charge_started", "charge_canceled"],
  },
  {
    label: "Hits",
    events: [
      "hit_incoming",
      "hit_evaded",
      "hit_absorbed",
      "hit_concluded",
      "hit_dealt",
      "hit_taken",
      "damage",
    ],
  },
  {
    label: "HP",
    events: ["heal", "hp_lost", "hp_capped", "knocked_out", "revived"],
  },
  {
    label: "Statuses",
    events: ["status_applied", "status_removed", "charges_changed"],
  },
  { label: "Zones", events: ["zone_created", "zone_removed"] },
  { label: "Resources", events: ["resource_changed"] },
  {
    label: "Battle",
    events: [
      "battle_started",
      "battle_ended",
      "unit_entered",
      "unit_exited",
      "dialogue",
      "variable_changed",
      "objective_changed",
    ],
  },
];

/** One option of the event select: the event and how it is written. */
export interface EventOption {
  event: string;
  label: string;
}

/**
 * Sorts the events of the schema into the groups of the picker.
 *
 * Args:
 *   events: The events the schema allows.
 *
 * Returns:
 *   The groups in order, each with the events of it that the schema allows;
 *   a group left empty is left out. An event that is in no group (one the
 *   engine added) makes a last group, `Other`; `any` comes first, without a
 *   group.
 */
export function groupEvents(events: readonly string[]): {
  any?: EventOption;
  groups: { label: string; options: EventOption[] }[];
} {
  const option = (event: string): EventOption => ({
    event,
    label: humanize(event),
  });
  const known = new Set(EVENT_GROUPS.flatMap((group) => group.events));
  const groups = EVENT_GROUPS.map((group) => ({
    label: group.label,
    options: group.events.filter((e) => events.includes(e)).map(option),
  }));
  const other = events.filter((e) => e !== ANY && !known.has(e)).map(option);
  return {
    any: events.includes(ANY) ? { event: ANY, label: "Any event" } : undefined,
    groups: [...groups, { label: "Other", options: other }].filter(
      (group) => group.options.length > 0,
    ),
  };
}
