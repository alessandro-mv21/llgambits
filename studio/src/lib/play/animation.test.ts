import { describe, expect, it } from "vitest";
import {
  BEAT_MS,
  beatsOf,
  cellsAt,
  effectiveSpeed,
  endOf,
  flashesAt,
  floatsAt,
} from "./animation";
import { eventView as event } from "./battle.fixture";

const step = (n: number, from: number[], to: number[]) =>
  event(n, { kind: "step", subject: "knight", data: { from, to } });
const hit = event(5, {
  kind: "damage",
  subject: "goblin",
  cause: "knight",
  data: { amount: 7 },
  hit: {
    source: "knight",
    target: "goblin",
    skill: "slash",
    direction: "front",
    critical: false,
    element: "physical",
    crit_chance: null,
    dodge_chance: null,
  },
});

describe("beatsOf", () => {
  it("turns a move into one step for each cell, one after the other", () => {
    const beats = beatsOf(
      [step(0, [0, 0], [1, 0]), step(1, [1, 0], [2, 0])],
      "normal",
    );
    const unit = BEAT_MS.normal;
    expect(beats).toEqual([
      {
        kind: "move",
        unit: "knight",
        from: [0, 0],
        to: [1, 0],
        at: 0,
        duration: unit,
      },
      {
        kind: "move",
        unit: "knight",
        from: [1, 0],
        to: [2, 0],
        at: unit,
        duration: unit,
      },
    ]);
    expect(endOf(beats)).toBe(2 * unit);
  });

  it("is faster at fast and gives nothing at off", () => {
    const events = [step(0, [0, 0], [1, 0])];
    expect(beatsOf(events, "fast")[0].duration).toBe(BEAT_MS.fast);
    expect(beatsOf(events, "off")).toEqual([]);
  });

  it("turns a hit into a flash of its target with the damage over it", () => {
    const beats = beatsOf([hit], "normal");
    expect(beats.map((beat) => [beat.kind, beat.unit])).toEqual([
      ["flash", "goblin"],
      ["float", "goblin"],
    ]);
    expect(beats[1]).toMatchObject({ text: "-7", tone: "damage" });
  });

  it("floats damage that is not a hit without flashing, and heals", () => {
    const beats = beatsOf(
      [
        event(0, { kind: "damage", subject: "goblin", data: { amount: 2 } }),
        event(1, { kind: "heal", subject: "knight", data: { amount: 5 } }),
      ],
      "normal",
    );
    expect(beats.map((beat) => beat.kind)).toEqual(["float", "float"]);
    expect(beats[1]).toMatchObject({
      unit: "knight",
      text: "+5",
      tone: "heal",
    });
    // Each event starts after the one before.
    expect(beats[1].at).toBe(BEAT_MS.normal);
  });

  it("says Miss over a unit that evades", () => {
    const beats = beatsOf(
      [event(0, { kind: "hit_evaded", subject: "goblin" })],
      "normal",
    );
    expect(beats).toMatchObject([
      { kind: "float", text: "Miss", tone: "miss" },
    ]);
  });

  it("ignores the events that nothing is drawn for", () => {
    expect(
      beatsOf([event(0, { kind: "turn_ended", subject: "knight" })], "normal"),
    ).toEqual([]);
  });
});

describe("what is drawn at a moment", () => {
  const unit = BEAT_MS.normal;
  const beats = beatsOf(
    [step(0, [0, 0], [1, 0]), step(1, [1, 0], [2, 0]), hit],
    "normal",
  );

  it("puts a moving unit on the cell it has reached", () => {
    expect(cellsAt(beats, 0).get("knight")).toEqual([0, 0]);
    expect(cellsAt(beats, unit - 1).get("knight")).toEqual([0, 0]);
    expect(cellsAt(beats, unit).get("knight")).toEqual([1, 0]);
    expect(cellsAt(beats, 2 * unit).get("knight")).toEqual([2, 0]);
    expect(cellsAt(beats, 0).has("goblin")).toBe(false);
  });

  it("lists the flashes and numbers that are on", () => {
    expect(flashesAt(beats, 0).size).toBe(0);
    expect([...flashesAt(beats, 2 * unit).keys()]).toEqual(["goblin"]);
    expect(floatsAt(beats, 2 * unit, 1).map((f) => f.text)).toEqual(["-7"]);
    expect(floatsAt(beats, endOf(beats), 1)).toEqual([]);
  });
});

describe("effectiveSpeed", () => {
  it("is off when the user asks for reduced motion", () => {
    expect(effectiveSpeed("fast", true)).toBe("off");
    expect(effectiveSpeed("fast", false)).toBe("fast");
  });
});
