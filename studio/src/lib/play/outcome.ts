import type { components } from "../api/schema";

/** How a result of a battle is called. */
export const RESULTS: Record<
  components["schemas"]["OutcomeView"]["result"],
  string
> = {
  victory: "Victory",
  defeat: "Defeat",
  draw: "Draw",
  interrupted: "Interrupted",
};

/** What a reason a battle ended says, in words; an unknown reason is shown as it is. */
export const REASONS: Record<string, string> = {
  objective: "An objective was reached",
  no_one_can_act: "No one could act any more",
  turn_limit: "The turn limit was reached",
  effect_cap: "A chain of effects went on too long",
  command_cap: "Too many commands were given in one turn",
};
