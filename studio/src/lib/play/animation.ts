import type { Cell } from "../board/geometry";
import type { EventView, Speed } from "./battle.svelte";

/** Milliseconds one beat of the animation lasts, by speed. */
export const BEAT_MS = { normal: 150, fast: 60 } as const;

/** What a number floating over a unit says: damage, healing or an evaded hit. */
export type FloatTone = "damage" | "heal" | "miss";

/**
 * One thing the animation draws, from `at` milliseconds after it starts for
 * `duration` milliseconds. The state it plays over is already the one after
 * the command: a beat only says what to show on top of it.
 */
export type Beat =
  /** A unit crosses one cell; it is on `from` until the beat is over. */
  | {
      kind: "move";
      unit: string;
      from: Cell;
      to: Cell;
      at: number;
      duration: number;
    }
  /** A unit that was hit flashes. */
  | { kind: "flash"; unit: string; at: number; duration: number }
  /** A number rises over a unit. */
  | {
      kind: "float";
      unit: string;
      text: string;
      tone: FloatTone;
      at: number;
      duration: number;
    };

/** A number floating over a unit, as it is on at some moment. */
export interface Float {
  /** Tells it from the others, those of other animations included. */
  id: string;
  unit: string;
  text: string;
  tone: FloatTone;
  duration: number;
}

/** How many beats a flash lasts, and how many a floating number. */
const FLASH_BEATS = 2;
const FLOAT_BEATS = 4;

/**
 * The beats of the events one command caused. Events take a beat each, one
 * after the other: a step moves a unit across a cell, a damage event floats
 * its amount (and flashes the target when it is the damage of a hit), a heal
 * floats its amount, an evaded hit floats "Miss". Nothing at speed `off`.
 */
export function beatsOf(events: EventView[], speed: Speed): Beat[] {
  if (speed === "off") return [];
  const unit = BEAT_MS[speed];
  const beats: Beat[] = [];
  let at = 0;
  const float = (subject: string, text: string, tone: FloatTone) =>
    beats.push({
      kind: "float",
      unit: subject,
      text,
      tone,
      at,
      duration: FLOAT_BEATS * unit,
    });
  for (const event of events) {
    const subject = event.subject;
    if (subject === null) continue;
    const amount = Number(event.data.amount ?? 0);
    if (event.kind === "step") {
      beats.push({
        kind: "move",
        unit: subject,
        from: event.data.from as Cell,
        to: event.data.to as Cell,
        at,
        duration: unit,
      });
    } else if (event.kind === "damage") {
      if (event.hit !== null) {
        beats.push({
          kind: "flash",
          unit: subject,
          at,
          duration: FLASH_BEATS * unit,
        });
      }
      float(subject, `-${amount}`, "damage");
    } else if (event.kind === "heal") {
      float(subject, `+${amount}`, "heal");
    } else if (event.kind === "hit_evaded") {
      float(subject, "Miss", "miss");
    } else {
      continue;
    }
    at += unit;
  }
  return beats;
}

/** When the last beat is over; 0 for no beats. */
export function endOf(beats: Beat[]): number {
  return Math.max(0, ...beats.map((beat) => beat.at + beat.duration));
}

const on = (beat: Beat, elapsed: number) =>
  beat.at <= elapsed && elapsed < beat.at + beat.duration;

/**
 * Where the units that move are drawn `elapsed` milliseconds in: on the cell
 * of the last step they have finished, or where their first step starts from.
 */
export function cellsAt(beats: Beat[], elapsed: number): Map<string, Cell> {
  const cells = new Map<string, Cell>();
  for (const beat of beats) {
    if (beat.kind !== "move") continue;
    if (!cells.has(beat.unit)) cells.set(beat.unit, beat.from);
    if (beat.at + beat.duration <= elapsed) cells.set(beat.unit, beat.to);
  }
  return cells;
}

/** The units that flash `elapsed` milliseconds in, with how long the flash lasts. */
export function flashesAt(beats: Beat[], elapsed: number): Map<string, number> {
  const flashes = new Map<string, number>();
  for (const beat of beats) {
    if (beat.kind === "flash" && on(beat, elapsed)) {
      flashes.set(beat.unit, beat.duration);
    }
  }
  return flashes;
}

/**
 * The numbers floating `elapsed` milliseconds in. `play` numbers the
 * animation the beats belong to, so that the ids of one animation are never
 * those of the next.
 */
export function floatsAt(
  beats: Beat[],
  elapsed: number,
  play: number,
): Float[] {
  return beats.flatMap((beat, index) =>
    beat.kind === "float" && on(beat, elapsed)
      ? [
          {
            id: `${play}-${index}`,
            unit: beat.unit,
            text: beat.text,
            tone: beat.tone,
            duration: beat.duration,
          },
        ]
      : [],
  );
}

/** The moments at which what is drawn changes, in order. */
export function momentsOf(beats: Beat[]): number[] {
  const moments = beats.flatMap((beat) => [beat.at, beat.at + beat.duration]);
  return [...new Set(moments)].sort((a, b) => a - b);
}

/** Whether the system asks for less motion. */
export function prefersReducedMotion(): boolean {
  return (
    typeof matchMedia === "function" &&
    matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

/** Speed `off` when the user asked the system for reduced motion. */
export function effectiveSpeed(
  speed: Speed,
  reduced: boolean = prefersReducedMotion(),
): Speed {
  return reduced ? "off" : speed;
}
