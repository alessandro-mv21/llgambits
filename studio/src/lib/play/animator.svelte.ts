import type { Cell } from "../board/geometry";
import {
  beatsOf,
  cellsAt,
  effectiveSpeed,
  flashesAt,
  floatsAt,
  momentsOf,
  type Beat,
  type Float,
} from "./animation";
import type { EventView, Speed } from "./battle.svelte";

/**
 * The animation of the command just carried out, over the state it left.
 *
 * `play` starts one, cutting short the one going on; `skip` ends it at once.
 * While it goes, `moved`, `flashes` and `floats` say what to draw on top of
 * the state; when it is over they are empty. It only draws: nothing waits for
 * it.
 */
export class Animator {
  #beats: Beat[] = $state.raw([]);
  /** Milliseconds since the start, as of the last moment something changed. */
  #elapsed = $state(0);
  #timers: ReturnType<typeof setTimeout>[] = [];
  /** How many animations have started, to tell their floats apart. */
  #plays = 0;

  /** Whether an animation is going. */
  get active(): boolean {
    return this.#beats.length > 0;
  }

  /** The cells that the units on the move are drawn on, instead of their own. */
  get moved(): Map<string, Cell> {
    return cellsAt(this.#beats, this.#elapsed);
  }

  /** The units that flash, with how long (ms) the flash lasts. */
  get flashes(): Map<string, number> {
    return flashesAt(this.#beats, this.#elapsed);
  }

  /** The numbers floating over units. */
  get floats(): Float[] {
    return floatsAt(this.#beats, this.#elapsed, this.#plays);
  }

  /** Animates the events of a command; nothing at speed `off` or reduced motion. */
  play(events: EventView[], speed: Speed): void {
    this.skip();
    const beats = beatsOf(events, effectiveSpeed(speed));
    if (beats.length === 0) return;
    this.#beats = beats;
    this.#plays += 1;
    this.#elapsed = 0;
    const moments = momentsOf(beats).filter((moment) => moment > 0);
    for (const moment of moments) {
      this.#timers.push(
        setTimeout(() => {
          if (moment === moments.at(-1)) this.skip();
          else this.#elapsed = moment;
        }, moment),
      );
    }
  }

  /** Ends the animation going, if any, at once. */
  skip(): void {
    for (const timer of this.#timers) clearTimeout(timer);
    this.#timers = [];
    this.#beats = [];
    this.#elapsed = 0;
  }
}
