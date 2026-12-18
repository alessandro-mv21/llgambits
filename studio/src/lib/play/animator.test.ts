import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BEAT_MS } from "./animation";
import { Animator } from "./animator.svelte";
import { eventView as event } from "./battle.fixture";

const unit = BEAT_MS.normal;
const events = [
  event(0, {
    kind: "step",
    subject: "knight",
    data: { from: [0, 0], to: [1, 0] },
  }),
  event(1, { kind: "heal", subject: "knight", data: { amount: 3 } }),
];

describe("Animator", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("draws the beats as time goes by and is idle when they are over", () => {
    const animator = new Animator();
    animator.play(events, "normal");
    expect(animator.active).toBe(true);
    expect(animator.moved.get("knight")).toEqual([0, 0]);
    expect(animator.floats).toEqual([]);

    vi.advanceTimersByTime(unit);
    expect(animator.moved.get("knight")).toEqual([1, 0]);
    expect(animator.floats.map((float) => float.text)).toEqual(["+3"]);

    vi.advanceTimersByTime(10 * unit);
    expect(animator.active).toBe(false);
    expect(animator.moved.size).toBe(0);
    expect(animator.floats).toEqual([]);
  });

  it("is cut short by a skip and by the next animation", () => {
    const animator = new Animator();
    animator.play(events, "normal");
    animator.skip();
    expect(animator.active).toBe(false);
    vi.advanceTimersByTime(10 * unit);
    expect(animator.floats).toEqual([]);

    animator.play(events, "normal");
    vi.advanceTimersByTime(unit);
    animator.play([events[1]], "fast");
    expect(animator.moved.size).toBe(0);
    expect(animator.floats.map((float) => float.text)).toEqual(["+3"]);
  });

  it("does nothing at speed off or with reduced motion", () => {
    const animator = new Animator();
    animator.play(events, "off");
    expect(animator.active).toBe(false);

    vi.stubGlobal("matchMedia", () => ({ matches: true }));
    animator.play(events, "normal");
    expect(animator.active).toBe(false);
    vi.unstubAllGlobals();
  });
});
