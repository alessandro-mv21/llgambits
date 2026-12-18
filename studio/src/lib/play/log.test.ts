import { describe, expect, it } from "vitest";
import {
  cursorAfter,
  dialogueOf,
  nestEvents,
  sectionsOf,
  type EventFilter,
} from "./log";
import {
  eventView as event,
  logGroup as group,
  turnStarted,
} from "./battle.fixture";

const all: EventFilter = { logOnly: true, unit: null, kind: null };

describe("nestEvents", () => {
  const events = [
    event(0, { kind: "knocked_out", subject: "goblin" }),
    event(1, {
      kind: "reaction_fired",
      log_only: true,
      data: { instance: 1, event: 0 },
    }),
    event(2, { kind: "heal", subject: "knight", reaction: 1 }),
    event(3, { kind: "step", subject: "knight" }),
  ];

  it("puts what a reaction does under the event that set it off", () => {
    const tree = nestEvents(events, all);
    expect(tree.map((node) => node.event.n)).toEqual([0, 3]);
    expect(tree[0].children.map((node) => node.event.n)).toEqual([1, 2]);
  });

  it("keeps the effects of a reaction in place when its report is hidden", () => {
    const tree = nestEvents(events, { ...all, logOnly: false });
    expect(tree[0].children.map((node) => node.event.n)).toEqual([2]);
  });

  it("filters by unit and by kind, lifting what is below a hidden event", () => {
    expect(
      nestEvents(events, { ...all, unit: "knight" }).map((n) => n.event.n),
    ).toEqual([2, 3]);
    expect(
      nestEvents(events, { ...all, kind: "heal" }).map((n) => n.event.n),
    ).toEqual([2]);
  });
});

describe("sectionsOf", () => {
  const log = [
    group(null, [
      event(0, { kind: "battle_started" }),
      turnStarted(1, 1, "knight"),
    ]),
    group(0, [event(2, { kind: "step" })]),
    group(1, [event(3), turnStarted(4, 2, "goblin")]),
    group(2, [event(5)]),
  ];

  it("keeps the start apart and splits the commands by the turn they were given in", () => {
    const sections = sectionsOf(log);
    expect(sections.map((s) => s.turn?.number ?? null)).toEqual([null, 1, 2]);
    expect(sections[1].groups.map((g) => g.index)).toEqual([0, 1]);
    expect(sections[2].turn).toEqual({
      number: 2,
      unit: "goblin",
      extra: false,
    });
    expect(sections[2].groups.map((g) => g.index)).toEqual([2]);
  });
});

describe("cursorAfter", () => {
  it("is 0 for the start and one past the position of a command", () => {
    expect(cursorAfter(group(null, []))).toBe(0);
    expect(cursorAfter(group(2, []))).toBe(3);
  });
});

describe("dialogueOf", () => {
  it("gives the lines of the last command only", () => {
    const talk = event(1, {
      kind: "dialogue",
      data: {
        id: null,
        lines: [{ speaker: "Elder", unit: null, text: "Run." }],
      },
    });
    expect(dialogueOf([group(0, [talk]), group(1, [event(2)])])).toEqual([]);
    expect(dialogueOf([group(0, [event(0)]), group(1, [talk])])).toEqual([
      { speaker: "Elder", unit: null, text: "Run." },
    ]);
  });
});
