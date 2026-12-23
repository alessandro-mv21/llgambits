# Code map of the engine

Where each part of the specification lives in `src/engine/`, in what order the
modules can be rewritten, what depends on Python, and the design decisions the
specification left open. The rules themselves are in the area documents (index:
[coverage](coverage.md)); the docstrings in `src/engine/` hold the details and
worked examples, one per module.

## How to run

```sh
uv run pytest
uv run ruff check src tests
uv run ruff format src tests
uvx pyright src
```

Modules are always imported and launched with the `src.` prefix.

### Command line

```sh
uv run python -m src.engine.cli play SCENARIO [--seed N] [--content DIR ...] [--record FILE]
uv run python -m src.engine.cli replay FILE
uv run python -m src.engine.cli describe KIND ID
uv run python -m src.engine.cli schema [KIND] [--out DIR]
```

- **`play`** plays the scenario with the minimal controller for every unit
  (both teams), prints one line per event without the events only the log
  keeps, then `Result: <result> (<reason>) after <turns> turns`. The default
  seed is 1. `--record FILE` saves the battle as a replay.
- **`replay`** plays a recorded battle again and prints
  `Replay OK: <n> commands`, or
  `Diverges at command <i>: expected <fingerprint>, got <fingerprint>`.
  `at start` in place of `command <i>` means that the events of the start
  differ; a command that the rules now refuse prints `got illegal: <reason>`
  in place of a fingerprint.
- **`describe`** prints what a content of the example project does, in
  English: its summary, then one line `<path>: <sentence>` for each entry of its
  lists (`effects[0]`, `reactions[1]`, `units[2]`...). A scenario names its units
  by their names. See [content, sentences](content.md#sentences).
- **`schema`** prints the JSON Schema of one kind of file (`elements`,
  `resources`, `statuses`, `passives`, `skills`, `zones`, `units`,
  `scenarios`, `commands`, `replays`), or all of them in one object. With
  `--out DIR` it writes `<kind>.schema.json` files instead.

| Exit code | Meaning |
|---|---|
| 0 | all went well |
| 1 | a replay diverges |
| 2 | invalid input: a `--content` directory that does not exist, content that does not load (one error per line on stderr), unknown scenario or content, a replay that cannot be read or is not one, a record file or a schema directory that cannot be written, wrong arguments |

**Which content.** Without `--content`, `play` reads the content of the example
project, `examples/sampler/content`. A project is a folder with a `project.json`
and a `content/` folder holding one folder per kind of content. Point `--content`
at any other folder of that shape:

```sh
uv run python -m src.engine.cli play wiegraf --seed 1 \
    --content examples/sampler/content --record /tmp/wiegraf.json
uv run python -m src.engine.cli replay /tmp/wiegraf.json
# Replay OK: 34 commands
```

### Recording and replaying from code

`Recorder(catalog, scenario_id, seed)` in `replay.py` creates and starts a
battle; `execute(command)` carries a command out and records it, refused
commands excepted; `commands` lists the accepted ones; `simulate(command)` plays
a command on a copy, as `Battle.simulate` does; `replay()` returns a snapshot (`Replay`), which
`save_replay`, `load_replay` and `check_replay` write, read and verify. A
`Recorder` can be driven by `play_out` like a `Battle`. `content_of` copies the
contents a scenario refers to, as a replay holds them; `catalog_of` loads such
a copy back into a catalog; `replay_scenario` gives the scenario id of a
replay. The file format, with
an example, is in [content](content.md#bozza-del-formato): a copy of the
contents used, the seed, the fingerprint of the start, each command with the
fingerprint of its events, and the outcome. `check_replay` compares
fingerprints only, and reports a command the rules now refuse as a
divergence. By default it plays on the contents the replay holds; given a
catalog, it plays the same scenario, seed and commands on that catalog's
definitions, so a divergence says that they changed in a way that matters to
the battle ([content](content.md#replay)).

### Telling events

`describe(event, names)` in `describe.py` turns one event into one line of
English; `TEMPLATES` has one function per `EventKind`. It depends only on
`events.py`, so the interface of the game can be written against events
alone. The same goes for definitions: `content/sentences.py` writes what a
content does as sentences, see [content, sentences](content.md#sentences).

### Example content

`tests/engine/fixtures/content/` holds the worked examples of the
specification as real files. `tests/engine/test_spec_examples.py` replays
them with scripted dice and asserts the numbers of the documents;
`test_cli.py` and `test_describe.py` use the same files.

| Scenario | Example it replays | Files it uses |
|---|---|---|
| `incendiario` | [events and reactions, numeric example](events-and-reactions.md#esempio-numerico) | passives `burning_mark`, `healing_fire`; statuses `mark`, `burn`, `fury`; skill `attack`; resource `ap` |
| `break_bar` | [resources and statuses, the break bar](resources-and-statuses.md#esempio-la-barra-di-break) | passive `rottura`; status `stunned`; resources `ap`, `break`; skill `heavy_blow` |
| `wiegraf` | [space, behind Wiegraf](space.md#esempio-alle-spalle-di-wiegraf) | passive `exposed_flanks`; skill `attack`; resource `ap` |

## Order of the modules

Each level imports only from the levels above it, so this is a good order to
rewrite the engine in. Paths are under `src/engine/`.

| Level | Modules | What they give |
|---|---|---|
| 0 | `constants.py`, `defs/base.py`, `content/errors.py` | fixed numbers, common types, load errors |
| 1 | `dice.py`, `events.py`, `defs/commands.py`, `defs/conditions.py`, `defs/stats.py` | PCG32 and neutral dice; events and fingerprints; commands, conditions, statistics as data |
| 2 | `defs/effects.py`, `describe.py` | effects as data; one line per event |
| 3 | `defs/reactions.py` | triggers, reactions, modifiers |
| 4 | `defs/content.py` | elements, resources, statuses, passives, skills, zones, unit models |
| 5 | `defs/scenario.py` | scenario, board, objectives |
| 6 | `catalog.py`, `space.py` | definitions by id; grid, paths, areas, facing |
| 7 | `state.py`, `content/units.py` | the state of a battle; unit model merging |
| 8 | `effects/base.py`, `numbers.py`, `content/refs.py` | the `Effect` protocol and handler registry; 64-bit checks; walking references |
| 9 | `conditions.py`, `effects/movement.py`, `effects/resources.py`, `effects/time.py`, `effects/zones.py`, `content/validate.py` | conditions and quantities; first effect families; cross-file validation |
| 10 | `stats.py`, `targeting.py`, `outcome.py`, `effects/do.py`, `content/loading.py` | effective statistics; aims and recipients; objectives; `Do`; loading |
| 11 | `damage.py`, `effects/statuses.py`, `timeline.py`, `reactions.py`, `setup.py` | damage formulas; statuses; the timeline; listeners; the initial state |
| 12 | `effects/life.py`, `effects/skills.py` | KO, leaving the field, heal; skill use and charges |
| 13 | `effects/direction.py`, `effects/hits.py`, `effects/turn.py` | direction effects; the phases of a hit; start, turns, end |
| 14 | `commands.py` | legality, legal commands, command to effects |
| 15 | `battle.py`, `controller.py` | the loop; the minimal controller |
| 16 | `replay.py` | recording and checking |
| 17 | `content/schema.py`, `content/sentences.py`, `content/writing.py` | JSON Schemas; content as sentences; content written back to files |
| 18 | `cli.py` | the command line |

One exception: `conditions.py` and `stats.py` need each other (a condition on
a percentage reads the effective maximum hit points, a modifier has a
condition). The import is made inside `conditions._effective_max_hp`; the
recursion ends because a `max_hp` modifier can have neither `if` nor `per`.

## Areas

Tests are under `tests/engine/`.

### Events and reactions

[Specification](events-and-reactions.md).

| Part | Modules and main functions | Tests |
|---|---|---|
| Event, fingerprint, canonical JSON | `events.py`: `EventKind`, `LOG_ONLY`, `Event` (with `reaction`, the report of the reaction it comes from), `HitSnapshot`, `canonical_json`, `fingerprint` | `test_events.py` |
| The loop (queue, order of rule 1, arrest, which reaction an event comes from, cap, consequences) | `battle.py`: `Battle.drain`, `Pending`, `Lineage`, `Battle.consequences`, `Battle.execute` | `test_cycle.py`, `test_turns.py` |
| Listeners, order of rule 2 (the fallen unit hears its own KO), triggers, limits | `reactions.py`: `listeners`, `_unit_listeners`, `triggered`, `_actor_matches` (cause, subject and each recipient of a skill), `spend_limit`, `reaction_effects`; `effects/life.py`: `KnockOut` (records `fallen_statuses`); `defs/reactions.py`: `TriggerDef` | `test_cycle.py`, `test_revive.py` |
| An effect for one recipient, with `if` and `chance` | `effects/do.py`: `Do`; `effects/base.py`: `Effect`, `Applied`, `Call`, `handles`, `skipped` | `test_life.py`, `test_cycle.py` |
| Using a skill (steps 1 to 5), from a reaction too | `effects/skills.py`: `UseSkill`, `AnnounceSkill`, `use_skill` | `test_skill_use.py`, `test_counters.py` |
| One line per event | `describe.py`: `describe` | `test_describe.py` |

### The hit

[Specification](hits.md).

| Part | Modules and main functions | Tests |
|---|---|---|
| The four phases, reduce and cancel | `effects/hits.py`: `StartHit`, `AnnounceHit`, `HitDamage`, `ConcludeHit`, `reduce_hit`, `cancel_hit` | `test_hits.py` |
| Damage formulas, immunity, minimum | `damage.py`: `hit_damage`, `indirect_damage` | `test_hits.py`, `test_damage.py` |
| Damage applied, KO, leaving the field | `effects/life.py`: `deal_damage`, `KnockOut`, `withdraw` | `test_life.py`, `test_knock_out.py` |
| Counterattacks | `effects/skills.py`: `use_skill` | `test_counters.py` |
| Preview | `battle.py`: `Battle.simulate`, `Simulation`; `dice.py`: `NeutralDice` | `test_simulate.py` |

### The timeline

[Specification](timeline.md).

| Part | Modules and main functions | Tests |
|---|---|---|
| Waits, tie-breaks, forecast | `timeline.py`: `wait`, `next_racer`, `forecast`, `racers`, `next_entry`, `turn_order` | `test_timeline.py`, `test_timeline_battle.py` |
| A turn step by step | `effects/turn.py`: `NextEntry`, `StartTurn`, `CheckSkip`, `TickStatuses`, `CloseTurn`, `FinishTurn` | `test_turns.py`, `test_turn_steps.py` |
| Delay, advance, extra turn, cancel | `effects/time.py`: `delay_turn`, `advance_turn`, `extra_turn`, `cancel_charging`, `cancel_charges` | `test_timeline_battle.py` |
| Charges | `effects/skills.py`: `StartCharge`, `ResolveCharge`; `state.py`: `ChargeEntry` | `test_timeline_battle.py` |

### The direction of the battle

[Specification](direction.md).

| Part | Modules and main functions | Tests |
|---|---|---|
| Dialogue, variables, objectives, skills, exit, reinforcements | `effects/direction.py`: `dialogue`, `set_variable`, `add_variable`, `set_objective`, `give_skill`, `take_skill`, `exit_unit`, `enter_unit` | `test_direction.py` |
| Objectives and default objectives | `outcome.py`: `check_outcome` | `test_outcome.py` |
| The direction as a listener | `reactions.py`: `listeners` (last) | `test_cycle.py`, `test_direction.py` |

### Resources and statuses

[Specification](resources-and-statuses.md).

| Part | Modules and main functions | Tests |
|---|---|---|
| Resources: change, limits, recovery, costs | `effects/resources.py`: `set_resource_value`, `gain_resource`, `lose_resource`, `set_resource`; `effects/turn.py` (recovery); `effects/skills.py` (costs) | `test_resources.py`, `test_turn_steps.py`, `test_skill_use.py` |
| Statuses: apply, groups, charges, removal, HP cap | `effects/statuses.py`: `apply_status`, `remove_status`, `remove_charges`, `drop_status`, `cap_hp` | `test_statuses.py` |
| Skipped turn | `effects/turn.py`: `CheckSkip`, `TickStatuses` | `test_turn_steps.py` |
| Heal, hit points lost, revive | `effects/life.py`: `heal`, `lose_hp`, `revive` | `test_life.py`, `test_revive.py` |

### Space

[Specification](space.md).

| Part | Modules and main functions | Tests |
|---|---|---|
| Grid, distance, areas, paths, jump | `space.py`: `Grid`, `distance`, `by_distance`, `ball`, `cross`, `cheapest_paths`, `path_problem` | `test_space.py`, `test_moves.py` |
| Facing and hit direction | `space.py`: `step_facing`, `facing_toward`, `facing_toward_nearest`, `hit_direction` | `test_space.py`, `test_moves.py`, `test_hits.py` |
| Reach, aims, recipients, `vertical_range`, `vertical` | `targeting.py`: `in_reach`, `on_the_board`, `candidate_aims`, `area_cells`, `skill_targets`, `valid_aims` | `test_targeting.py` |
| Steps of a move | `effects/movement.py`: `Move`, `Step`, `occupied`, `move_cost` | `test_moves.py` |
| Zones | `effects/zones.py`: `create_zone`, `drop_zone` | `test_zones.py` |
| Without a grid | `targeting.py`, `commands.py`, `effects/skills.py` | `test_gridless.py` |

### Modifiers and conditions

[Specification](conditions.md).

| Part | Modules and main functions | Tests |
|---|---|---|
| Effective statistics | `stats.py`: `stat`, `stat_breakdown` (`StatBreakdown`, `StatPart`); `defs/stats.py`: `stat_limits` | `test_conditions.py`, `test_stat_breakdown.py`, `defs/test_stats.py` |
| Conditions, quantities, "I" and "the other" | `conditions.py`: `holds`, `amount`, `Context`, `event_context`, `who`, `other_of` | `test_conditions.py` |

### Commands

[Specification](commands.md).

| Part | Modules and main functions | Tests |
|---|---|---|
| Validation and reasons | `commands.py`: `validate`, `skill_problem` | `test_moves.py`, `test_skill_use.py` |
| Legal commands, hypothetical questions | `commands.py`: `legal_commands`, `aims_for`, `recipients_for`, `command_effects` | `test_moves.py`, `test_skill_use.py` |
| Simulation with neutral dice | `battle.py`: `Battle.simulate` | `test_simulate.py` |
| Minimal controller, automatic battle | `controller.py`: `choose`, `play_out`, `CONTROLLERS`, `controller_named` | `test_controller.py` |

### Content, replay and end of the battle

[Specification](content.md).

| Part | Modules and main functions | Tests |
|---|---|---|
| Formats as models | `defs/` | `defs/` |
| Loading, unit models, the three levels of validation | `content/loading.py`: `read_documents`, `check_documents` (the catalog of what loads and every error), `build_catalog`, `load_catalog`; `content/units.py`: `resolve_unit`, `merge_unit`, `explain_unit` (the layer each value of a unit comes from); `content/validate.py`: `check_catalog`; `content/refs.py`: `used_in`, `referenced_content` | `content/test_loading.py`, `content/test_validate.py`, `content/test_units.py` |
| Error paths | `content/errors.py`: `ContentError`, `field_path`, `validation_problems` | `content/test_loading.py`, `content/test_validate.py` |
| Dice | `dice.py`: `Pcg32`, `BattleDice` | `test_dice.py` |
| Replay | `replay.py`: `Recorder` (`execute`, `simulate`, `commands`, `replay`), `content_of`, `catalog_of`, `replay_scenario`, `check_replay`, `save_replay`, `load_replay` | `test_replay.py` |
| Outcome, turn limit, effect and command caps | `battle.py`: `Battle.consequences`, `Battle.execute`, `Battle.drain` | `test_turns.py`, `test_cycle.py`, `test_moves.py`, `test_skill_use.py` |
| 64-bit checks | `numbers.py`: `note_overflow`, `percent_of` | `test_numbers.py`, `test_simulate.py` |
| Schemas and command line | `content/schema.py`: `schema_for`, `all_schemas`, `REFERS_TO`, `FREE_IDS` (descriptions, `x-refers-to`, `x-unit`); `defs/reactions.py`: `EVENT_FILTERS`; `cli.py`: `main` | `content/test_schema.py`, `test_cli.py` |
| Content as sentences | `content/sentences.py`: `summarize`, `describe_entries`, `describe_reaction`, `describe_modifier`, `describe_condition`, `describe_effect_entry`, `catalog_namer`, `with_units` | `content/test_sentences.py`, `test_cli.py` |
| Writing files, renaming references | `content/writing.py`: `format_document`, `content_hash`; `content/refs.py`: `rename_references`; `catalog.py`: `parse_content` | `content/test_writing.py`, `content/test_refs.py` |

### Data model

[Specification](data-model.md).

| Part | Modules and main functions | Tests |
|---|---|---|
| State and instances | `state.py`: `BattleState`, `UnitState`, `StatusInstance`, `ZoneInstance`, `Timeline`, `Turn`, `Hit`, `Outcome`, `new_number` | `test_state.py` |
| Initial state from a scenario | `setup.py`: `new_state` | `test_setup.py` |
| Catalog | `catalog.py`: `Catalog`, `KINDS` | `content/test_loading.py` |

## What depends on Python

A rewrite has to decide each of these on purpose.

- **Floor division.** `//` rounds down, also with a negative operand;
  GDScript and C# truncate toward zero. The only division of the rules whose
  dividend can be negative is the one in `stat`
  ([content, porting](content.md#per-il-porting): `-3750 // 100` is `-38`).
  Where a division rounds up, with positive operands, the code writes
  `(a + b - 1) // b` (the wait on the timeline), which gives the same result
  in every language; never `-(-a // b)`.
- **Unbounded integers.** Python never overflows. The engine reports the
  calculations that would overflow 64 bits instead of changing them
  ([content, checked sites](content.md#64-bit-checked-and-unchecked-sites)).
- **pydantic models are the format, the validation and the schema at once**
  (`defs/`). Unknown fields are refused, definitions are frozen, and three
  keys differ from the Python names: `if`, `not`, `from`. Discriminators
  (`type`, `quantity`, `format`, `id`) have no default. A Godot version needs
  its own loader for these files, or the generated schemas.
- **Order.** A `set` is only used to ask whether something is in it
  (fired limits, occupied cells, obstacles), never to list anything. The code
  relies on two properties that a port must reproduce:
  - a `dict` keeps insertion order: `state.units` is in the order of the
    scenario, then the reserve; the catalog is in load order. Zones are the
    exception, stored by cell and always sorted by `(y, x)` before being
    read;
  - `sorted` is **stable** and `min` returns the first of equal values.
    `reactions.listeners` puts the cause first and the subject second with a
    stable sort, which keeps scenario order for the others, and the nearest
    enemy and the nearest cell are chosen with `min`. GDScript's
    `Array.sort_custom` is not stable: add the position to the sort key.
- **State copy.** `Battle.simulate` is `copy.deepcopy(state)` followed by
  replacing the dice with `NeutralDice`. `Catalog`, every definition, `Grid`
  and `Event` return themselves from `__deepcopy__`, so they are shared. In
  Godot each state class needs its own copy method (see
  [data model, porting](data-model.md#per-il-porting)).
- **Events** are immutable by contract: `data` is wrapped in a read-only
  mapping, and nothing modifies a value already emitted.
- **Effect dispatch** is a registry filled by the `@handles` decorator;
  importing `src.engine.effects` registers the handlers. Internal effects
  (turn, hit, skill, step) are small frozen classes with an `apply` method.

## Design decisions

Choices the specification did not settle, or where the code deliberately
differs from a first reading of it. They were decided on 16 December: each
point says what the code does (`Rule:`) and which tests pin it (`Pinned:`).
"Not pinned" means that no test fails if the behaviour changes.

Already settled (15 December): the engine will not be ported bit for bit, so
`numeric_overflow` events stay in the fingerprint, content integers are not
bounded at load and the names of the checked calculations are not frozen.

### Events, reactions and the loop

1. **Order of the reaction reports in the log.**
   Rule: each event is logged and immediately followed by the
   `reaction_fired` / `reaction_blocked` reports of the reactions to it.
   Pinned: `test_cycle.py::test_the_reports_of_reactions_follow_the_event_they_answer_in_the_log`.
2. **The effect cap after the outcome is set is silent.**
   Rule: the queue is dropped and nothing says so; a victory dialogue can be
   cut short without a trace.
   Pinned: `test_cycle.py::test_a_battle_that_is_already_over_keeps_its_outcome_when_the_cap_stops_what_follows`.
3. **Automatic turns count toward one command's cap.**
   Rule: the effects of the turns that follow a command belong to its chain.
   With two units stunned forever the battle ends `interrupted`
   (`effect_cap`) after 166 turns instead of a draw at the turn limit of
   1000.
   Pinned: the counting rule by
   `test_turns.py::test_the_effects_of_the_following_turns_count_toward_the_cap_of_the_command`;
   the stunned case is not pinned.
4. **`hit_dealt` and `hit_taken` for a zone look at the cell.**
   Rule: for a zone created by a unit, `hit_dealt` means "the unit on my cell
   deals a hit", while "I" in its conditions is its creator.
   Pinned: `test_cycle.py::test_a_zone_hears_hits_dealt_and_taken_by_the_cells_of_the_units`.
5. **A zone placed by the scenario cannot listen to hits.**
   Rule: `role: cause|subject` is accepted on a zone without a source (it
   looks at the cell), `hit_dealt` and `hit_taken` are refused at load.
   Pinned: `content/test_validate.py::test_a_zone_placed_without_a_source_still_has_roles_because_they_look_at_the_cell`.

### Zones

6. **Creating a zone again on its cell makes a new one.**
   Rule: turns and limits restart, unlike a status applied again, which keeps
   its instance and limits.
   Pinned: `test_zones.py::test_a_zone_on_a_cell_is_replaced_first_removed_then_created`,
   `test_a_new_zone_is_born_in_its_own_effect`.
7. **A zone made by a status's reaction belongs to who applied the status.**
   Rule: that unit is its source and its "I", not the bearer of the status.
   Pinned: `test_zones.py::test_the_zone_a_status_makes_comes_from_whoever_applied_the_status`.
8. **A new zone does nothing to whoever already stands there.**
   Rule: it hears only later events; an "on creation" effect has to be in the
   skill itself.
   Pinned: `test_zones.py::test_a_new_zone_does_not_hear_its_creation_but_hears_the_events_after`.

### Hits

9. **An evaded hit still says whether it was critical.**
   Rule: the three numbers are drawn and the events of an evaded hit carry
   `critical` as rolled, so a reaction can ask "was it a critical?".
   Pinned: `test_hits.py::test_the_first_percentage_is_the_dodge_and_the_second_the_critical`.
10. **Power 0 or attack 0 still deals 1.**
    Rule: the minimum applies unless a factor of the immunity list is zero, so
    a "touch" skill with power 0 deals 1 damage.
    Pinned: the minimum rule in `test_damage.py`; the attack 0 case by
    `test_hits.py::test_defence_never_goes_below_zero_and_the_minimum_is_one`;
    the power 0 case is not pinned.

### Using skills and commands

11. **A user that falls before the announcement uses nothing.**
    Rule: if the reactions to its turning or to its costs take it out,
    nothing is announced; the costs stay paid and the action spent.
    Pinned: `test_skill_use.py::test_a_user_knocked_out_by_the_reaction_to_its_turn_announces_nothing`,
    `test_a_user_knocked_out_by_the_reaction_to_its_cost_announces_nothing`.
12. **Paying a cost has no cause.**
    Rule: `resource_changed` with reason `cost` has `cause: null`, so a
    reaction with `role: cause` never fires on the bearer's own payments.
    Pinned: `test_skill_use.py::test_the_costs_are_paid_in_the_order_of_the_skill`.
13. **An `all` skill used by a reaction is aimed at its user.**
    Rule: its own cell (nothing without a grid); the recipient of `use_skill`
    is not looked at, though it must still exist.
    Pinned: `test_counters.py::test_a_skill_with_the_all_area_is_aimed_at_the_cell_of_its_user`.
14. **`use_skill` on a fallen recipient behaves the same in both modes.**
    Rule: a KO unit is a recipient with a grid (it keeps its cell) and
    without one (it is aimed by id): the skill is announced with no
    recipients, and the reactions to `skill_used` fire. An exited unit, or
    one in the reserve, gives `no_recipient` in both modes.
    Pinned: `test_counters.py::test_a_knocked_out_recipient_still_has_a_cell_and_the_skill_reaches_no_one`,
    `test_a_recipient_with_no_cell_cannot_be_aimed_at`,
    `test_without_a_grid_a_knocked_out_recipient_is_aimed_at_and_reaches_no_one`,
    `test_without_a_grid_a_recipient_that_has_left_gives_no_recipient`.
15. **KO units can be aimed without a grid.**
    Rule: a unit aim without a grid must be on the field or knocked out
    (`targeting.on_the_board`), as a grid accepts their cell; a unit that has
    exited or is in the reserve cannot be aimed. Recipients are still
    filtered by `alive`, so a skill with `alive: true` aimed at a KO unit
    reaches no one and one with `alive: false` (a revive) reaches it. A
    charge aimed at a unit that then goes KO follows the same rule.
    Pinned: `test_gridless.py::test_a_knocked_out_unit_can_be_aimed_at_but_one_that_has_left_cannot`,
    `test_a_charge_aimed_at_a_unit_that_goes_down_reaches_it_only_with_alive_false_effects`,
    `test_a_charge_aimed_at_a_unit_that_has_left_reaches_no_one`;
    `test_targeting.py::test_without_a_grid_any_unit_on_the_field_or_knocked_out_can_be_aimed_at`.
16. **Message for a target given to an `all` skill without a grid.**
    Rule: `this skill takes no target`, whoever the target is (with a grid
    the aim is the user and the message stays `this skill aims at its user`).
    Pinned: `test_skill_use.py::test_skill_commands_without_a_grid`.
17. **Refused commands do not count toward the command cap.**
    Rule: a decider that only sends illegal commands is never stopped by the
    engine; `play_out` lets the `IllegalCommand` out instead of asking again.
    Pinned: `test_moves.py::test_the_commands_of_a_turn_are_counted_and_a_refused_one_is_not`,
    `test_controller.py::test_a_controller_that_sends_an_illegal_command_is_not_covered_up`.
18. **A charged counterattack can bounce across turns.**
    Rule: the lineage does not cross the timeline, so two charged
    counters without the tag condition answer each other until the turn
    limit; content must write "the hit is not from a reaction".
    Not pinned.

### Turns and outcome

19. **A team with no unit at all counts as out.**
    Rule: a scenario with only player units and no written objectives ends in
    victory, 0 turns, right after `battle_started`.
    Not pinned (the default objectives are, in `test_outcome.py`).

### Direction

20. **`exit` works on KO units and on units at 0 hit points.**
    Rule: content can dodge a `unit_state: ko` objective (a defeat on "Frisk is
    KO" plus a direction reaction that makes Frisk exit on `knocked_out`), and
    a unit that exits at 0 hit points is never knocked out.
    Pinned: `test_direction.py::test_a_unit_that_is_knocked_out_can_exit_and_frees_its_cell`,
    `test_a_unit_that_exits_with_no_hit_points_left_is_never_knocked_out`.
21. **A dying unit does not hear its own damage.**
    Rule: at 0 hit points a unit no longer fights, so "last words" reactions
    to the damage cannot live on the dying unit; they go on the direction,
    another unit or a zone.
    Pinned: `test_cycle.py::test_bearers_out_of_the_fight_and_newborns_do_not_listen`,
    `test_life.py::test_reactions_to_lethal_damage_cannot_save_the_target`.
21b. **A unit's statuses and passives hear its own `knocked_out`.**
    Rule: the only exception to point 21, and only with the role `subject`:
    the reactions of the fallen unit's statuses and passives are collected
    before its statuses are removed, after the cause's and before the other
    units'. A "Reraise" status or an "auto-life" passive with
    `once_per_battle` is ordinary content (`revive` its bearer). A unit
    revived in the chain of its own KO keeps its team in the battle, and a
    unit knocked out during its own turn loses the rest of that turn even if
    it is revived (`Turn.knocked_out`).
    Pinned: `test_revive.py::test_the_fallen_unit_hears_only_its_own_knock_out_as_subject`,
    `test_who_answers_a_knock_out_cause_first_then_the_fallen_unit_then_the_others`,
    `test_a_unit_knocked_out_and_revived_during_its_own_turn_loses_the_rest_of_it`,
    `test_a_boss_revived_in_the_chain_of_its_knock_out_keeps_the_battle_going`.
22. **A zone never hears the exit of the unit on its cell.**
    Rule: the unit has no cell by the time `unit_exited` is answered.
    Not pinned.
23. **`unit_turned` on entry is emitted even if nothing changes.**
    Rule: a reinforcement written with a facing still emits it, with `before`
    equal to `after`.
    Pinned: `test_direction.py::test_a_reinforcement_written_with_a_facing_keeps_it_and_says_so`.
24. **Reinforcements keep the order of the reserve.**
    Rule: an entering unit stays in the unit order where the reserve lists it,
    after the scenario units. [Space](space.md#senza-griglia) says "at the end
    of its side", which could mean the order of entry.
    Pinned: `test_setup.py::test_the_units_keep_the_order_of_the_scenario_with_the_reserve_last`;
    the order of entry is not pinned either way.
25. **Giving or taking a skill emits no event.**
    Rule: the log does not show it.
    Pinned: `test_direction.py::test_a_skill_is_given_at_the_end_of_the_list_once_and_changes_no_definition`.

### Vocabulary and content

26. **`extra_turn` carries no data.**
    Rule: an extra turn never changes readiness, so the event has no
    before/after.
    Pinned: `test_timeline_battle.py::test_an_extra_turn_goes_last_in_the_queue_and_changes_no_readiness`.
27. **Charges above the maximum of a status are a load error.**
    Rule: `apply_status` with `charges` above the `charges` of the status is
    refused at `charges` (`status "shield" holds at most 3 charges`). Applying
    a status again adds the charges and still caps them at the maximum at run
    time.
    Pinned: `content/test_validate.py::test_charges_above_the_maximum_of_the_status_are_an_error`;
    the cap when applied again, in
    `test_statuses.py::test_applying_again_adds_the_charges_up_to_the_maximum`.
28. **Starting hit points are checked against the base `max_hp`.**
    Rule: a passive that lowers `max_hp` lets a scenario start a unit above its
    effective maximum (hp 80 with maximum 50); the excess is removed with
    `hp_capped` at its first turn.
    Pinned: the base check in `content/test_validate.py`; the cap at the first
    turn is not pinned for this case.
29. **`sides` and `alive` are refused where they mean nothing.**
    Rule: in a skill entry with `to: cells` or `to: user`, writing `sides` or
    `alive` (even with their default values) is a load error: `sides is only
    for to=units`, `alive is only for to=units`. A `revive` entry that is not
    `to: units` with `alive: false` keeps its own message, which comes first.
    Pinned: `defs/test_effects.py::test_sides_and_alive_are_only_for_units`,
    `test_revive_in_a_skill_needs_alive_false`.
30. **Types are strict at load.**
    Rule: each file is validated in strict mode: `"80"`, `true` and `100.0`
    are errors where an integer is expected, and `1` where a boolean is.
    Arrays are still accepted for cells and strings for enums. Definitions
    built in code are not affected.
    Pinned: `content/test_loading.py::test_a_value_of_the_wrong_type_is_a_load_error`,
    `test_cells_and_enums_load_from_json_values`.
31. **`enter` names a unit of the reserve.**
    Rule: an `enter` effect of the direction that names a unit that is not in
    the reserve of its scenario is a load error at `unit`: `unit "b" is not
    in the reserve of scenario "test"`. Before, it loaded and did nothing.
    Pinned: `content/test_validate.py::test_entering_a_unit_that_is_not_in_the_reserve_is_an_error`.
32. **`unit_state: on_field` holds at 0 hit points before the KO is applied.**
    Rule: a unit taken to 0 is still on the field while the reactions to the
    damage run; a condition that means "alive" also checks hit points. The
    `incendiario` fixture adds `hp > 0` to its boss's half-life reaction, so
    a boss taken from 60 to 0 in one blow says nothing.
    Pinned: `test_spec_examples.py::test_the_boss_knocked_out_in_one_blow_says_nothing`.
