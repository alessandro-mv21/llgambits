# Engine phase before the studio: revive, KO aim without a grid, open points

Short design, agreed on 16 December 2026. It comes before the
[studio design](2026-12-16-studio-design.md): this is the last phase that
changes the logic of combat and turns. After it, the studio and later work
(gambits) leave that logic alone and act on controllers only.

## Intent

The engine had left reviving a KO unit out of scope (coverage.md, *Fuori
perimetro*); the user wants it back, because it is too common in the genre to
miss. Reviving also exposes a gap: without a grid a KO unit cannot be aimed,
so a revive skill would have no target in the gridless battles (E33,
Undertale). The same phase closes the open design points of
[code-map.md](../../engine/code-map.md#open-design-points), which the user
delegated ("the most reasonable choice").

Considered and left out by the user: hits grouped into one attack with rules of
their own (parry them all to counter), taunt, cover (hits redirected to a
protector).

## Approaches

One sensible way: extend the existing vocabulary (a new effect, a new event, a
narrow listening exception) rather than add a subsystem. A "revive" status
flag, or a revive built into the KO itself, were set aside: they would make
auto-revive a special case of the KO instead of ordinary content.

## Design

### The `revive` effect

- Fields like `heal`: `amount` or `max_hp_percent`, exactly one of the two.
- It works only on a unit that is KO. On a unit that fights, has exited or is
  in the reserve it is skipped (`effect_skipped`, with a reason).
- Skills reach KO units with `alive: false`, as today.
- The unit comes back on its own cell, which a KO unit keeps occupying, with the
  hit points given (capped at its effective `max_hp`). It has no statuses (they
  were removed at the KO); its facing and resources stay as they were at the KO.
- It goes back into the timeline with readiness 0, like a reinforcement. A
  pending extra turn of the unit is taken if the unit fights when its turn
  comes, as for any unit.
- New event `revived`: cause = whoever revived it (if any), subject = the unit,
  data with the hit points restored and the resulting hit points. It is a
  trigger event, has a narration line and is documented in the events table.

### Reacting to one's own KO (auto-revive)

Today a unit that falls hears nothing and loses its statuses at once. New and
only exception: the statuses and passives of a unit hear the `knocked_out`
event of that unit (role `subject`). Their reactions are collected before the
statuses are removed, so a "Reraise" status (reaction to its bearer's KO:
`revive` 25 % to the bearer) or an "auto-life" passive with `once_per_battle`
is ordinary content.

The outcome of the battle is decided after the chain: a unit revived in the
same chain as its KO keeps its team in the battle, even if it was the last one
standing, and a boss revived that way is not KO for the objectives.

The exception is about `knocked_out` only: a dying unit still does not hear the
damage that takes it to 0 (open point 21 stays).

### KO units can be aimed without a grid (open point 15)

Without a grid, a unit aim may also be a KO unit (not an exited unit or one in
the reserve), as on a grid. Recipients are still filtered by `alive`. Expected
consequence: `use_skill` on a fallen recipient behaves the same in both modes
(open point 14), and a charge aimed at a unit that then goes KO follows the
same rule; timeline.md is aligned. The tests that pin the old rule change.

### The other open points

All the others stay as the code does them now, because they are tested,
documented and do not limit the design. The exceptions only touch content
loading and messages:

| Point | Decision |
|---|---|
| 14, 15 | Changed as above. |
| 16 | The message becomes `this skill takes no target`. |
| 27 | An `apply_status` that writes more `charges` than the status's maximum is a load error. Applying again still caps at the maximum at run time. |
| 29 | `sides` and `alive` on an entry with `to: cells` or `to: user` are a load error. |
| 30 | Strict types at load: `"80"`, `true` or `100.0` where an integer is expected are load errors (before an LLM writes content). |
| new | `enter` naming a unit that is not in the scenario's reserve is a load error (the final review found it loads and silently does nothing). |
| new | `unit_state: on_field` stays true for a unit at 0 hit points before its KO is applied (a rule, unchanged); the `incendiario` fixture adds `hp > 0` to its condition so the boss no longer speaks at 0 HP. |

code-map.md's *Open design points* becomes *Design decisions*, each with its
decision.

### What the studio needs from the events

Two additions that change no rule but change what events carry, so they belong
here, before the logic is frozen (they change fingerprints, which this phase
accepts anyway):

- **Origin of every event:** the command that started the chain, or the
  reaction whose effect emitted the event (the index of its `reaction_fired`
  report in the log). With it the studio nests the consequences of a reaction
  under the reaction, which the log order alone does not allow.
- **Chances on the hit:** the hit events carry the dodge and critical chances
  computed when the hit started, so the studio's preview shows the engine's
  numbers instead of recomputing them from a state that the chain may have
  changed.
## Constraints

- Same rules as the engine plan: integers only, defined orders, no backwards
  compatibility, docs in English, tests that pin each rule with distinct values.
- The spec (docs/engine/) gets the new effect, event and exception with a
  numeric example and the edge cases (revive on a non-KO unit, revive and the
  outcome in the same chain, auto-revive with `once_per_battle`).
- Replays recorded before this phase may stop checking: acceptable.

## Left to the builder

The exact reason strings, the narration wording, where the listening
exception lives in the code, how the origin is represented in the event (and in
its canonical JSON), and the test layout.
