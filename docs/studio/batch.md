# Batch simulation

One battle shows what can happen; a **batch** shows what usually happens. It
plays the same scenario many times, once for each seed of a range, with both
teams commanded by controllers, and adds up what the logs say: who wins and how
often, how long a battle lasts, who deals and takes the damage, which skill does
the work. Where Play answers "what does this command do?", the batch answers "is
this scenario balanced?".

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/batch-dark.png">
  <img alt="The Batch tab after a run of 100 battles on Close quarters: the results bar, the turns histogram, the units and the damage by skill" src="images/batch-light.png">
</picture>

## Running a batch

The **Batch** tab is in the bottom panel, in Design and in Play.

| Field | Meaning |
|---|---|
| **Scenario** | The scenario to play. A scenario that cannot be played is not in the list; a note says which and why |
| **First seed** | The seed of the first battle. It starts as the project's seed |
| **Battles** | How many battles, from 1 to 1000. The seeds are the first one and the ones after it: 100 battles from seed 1 are the seeds 1 to 100 |
| **Player** and **Opponent** | The controller of each team |

**Run batch** starts it. The battles are played in the background, in several
worker processes at once (one fewer than the processor has cores, and never more
than there are battles), so the page stays usable. How long it takes depends on
the scenario and the machine: on the example project, on 16 cores, 300 battles
of *Two vs two* took 2.5 seconds and 1000 took 5.4. A bar shows **12 of 100
battles** while it runs; the results appear when it ends, or when you cancel it.
**Cancel** stops it: the battles not yet started are not played, the ones that
finished are kept and shown, and a notice says "The batch was cancelled after 40
of 100 battles". Switching to another tab, or between Design and Play, does not
stop it.

Running a batch on a scenario replaces that scenario's previous batch: its
results are gone, so export them first if you want to keep them. Batches of
other scenarios are not touched.

The same scenario, seeds and controllers always give the same batch,
number for number: a seed fixes every die and the controllers decide without
dice.

If a battle fails (a controller answers with a command the rules refuse, for
instance) the batch stops and says so: **The batch stopped because a battle
failed**, with the reason. The battles that finished are kept.

### The controllers

Only **registered controllers** are offered: there is no Manual here, since
nobody is there to give the commands. Today the engine registers one, `basic`,
which is deliberately minimal (it attacks the first enemy it can reach, else
walks towards the nearest one, else ends its turn; see [Playing a
battle](playing.md#registering-a-controller)). The tab reminds you of it: **Results
are only as good as the controllers.**

This is the caveat to read every number with. A batch measures a scenario
**as played by those controllers**. If `basic` never uses a heal, the batch says
nothing about how strong healing is; if it always attacks the nearest unit,
focus fire is not measured. A scenario that "wins 91%" against `basic` may be
lost by a human, and one that loses may simply need a smarter controller. The
batch becomes a balance tool as the controllers do: with gambits written by
a player, a batch will measure the strategy, and what it counts will be the
same. Until then it is best for **comparing**: the same controllers before and
after an edit, or two scenarios against each other.

The controllers are fixed at the start of a battle: neither a batch nor a
battle in Play switches them half-way.

## What the results say

Everything below is counted from the **events of the battles** that finished,
by the studio and nothing else: it knows no rule. When a figure surprises you,
open one of the battles (below) and read its log.

### Results

How the battles ended, from the point of view of the **player's team**, in
percent of the battles finished, to one decimal:

- **Victory**: a victory objective holds;
- **Defeat**: a defeat objective holds;
- **Draw**: a draw objective holds, objectives with different outcomes hold at
  once, no one can act any more, or the **turn limit** was reached;
- **Interrupted**: a chain of effects went on too long, or a turn took too many
  commands (the engine's caps against content that never stops).

The rules of how a battle ends are in [Contents, replays and the end of the
battle](../engine/content.md#fine-della-battaglia). A lot of *Draw* with the
reason "The turn limit was reached" usually means the controllers do not finish
the job (two units that cannot reach each other), not that the scenario is long;
*Interrupted* means that some content loops, and is worth opening. The
percentages add up to 100, give or take the rounding.

### Turns

The **mean** number of turns per battle, to two decimals, and a histogram: one
bar for each number of turns from the shortest battle to the longest, as tall as
the number of battles that lasted that long (hover a bar for its count). A
**turn** is a turn started in the battle, as in the "Turn 23 of 1000" of Play.

A histogram with one tall bar is a scenario that is always about the same
length. A wide or two-peaked one has two ways of going: a fast victory and a
long fight.

### Units

For every unit of the scenario, three **means per battle**:

- **Damage dealt**: the damage whose cause is the unit;
- **Damage taken**: the damage the unit suffered, whoever caused it;
- **Knocked out**: how many times the unit was knocked out per battle. A unit
  that falls in 3 battles out of 4 has 0.75. It is more than 1 only when units
  can be revived.

The amounts are those of the `damage` events: the whole damage, **including the
part beyond the hit points the target had left**. A hit of 130 on a unit with
65 left counts 130, as the log shows. So Damage taken over a battle can be more
than the unit's hit points, and the total damage dealt is not "hit points
removed". Healing is not counted.

Damage with **no cause unit** (a status that ticks, a zone, an effect that no
unit owns) counts as taken by its target and is not dealt by anyone, so the
sum of the dealt column can be less than the sum of the taken column.

A **mean** is over all the battles finished, a battle in which the unit did
nothing counting 0. Example: 4 battles in which Pippo deals 100, 0, 150 and 50
have a mean of (100 + 0 + 150 + 50) / 4 = **75**. A unit that always falls in the
first turn and one that never fights both look small: read the figure next to
Knocked out.

Means are rounded to two decimals, and a unit that never dealt, took or
suffered anything appears with 0.

### Damage by skill

The mean damage per battle that each **skill** caused, counted from the skill
of the hit the damage belongs to. Damage that belongs to no hit (a status that
ticks) is listed under **other**. A skill that never dealt damage is not
listed, and when no one did, the table says so.

The sum of the column is the mean damage dealt plus any causeless damage. Use it
to see what the controllers lean on: if *attack* is 98% of the damage, the
other skills are not used or do nothing in that scenario.

### Objectives reached

For each objective, **in how many battles it held**: "34 of 100". Several
objectives can hold in the same battle, and a battle counts once for one
objective however many times it was checked. A scenario with no objectives (or
none that held) says "No objective was reached".

### Battles

One row per battle: **seed**, **result**, **reason** (in words: *An objective
was reached*, *The turn limit was reached*...) and **turns**. This is the list
to look for the outliers in: the longest battle, the one lost.

**Open** on a row starts that battle in Play, on the **content of the batch**
(the one it was run on), with the recorded commands as history, both teams manual
and the cursor at the start. The header says **`Batch <scenario>, seed 7`**. From
there you can step through it, read its log, go back and try another command,
and save it as a [replay](replays.md).

**Export JSON** downloads the figures of the batch (settings, summary and
battle rows) as `batch-<scenario>.json`, to keep or to process elsewhere.

## The results as a snapshot

A batch holds the content it started with, and its results stay on screen as the
snapshot of that run: editing the content afterwards does not change or mark
them. The form keeps the scenario, the seeds and the controllers it ran
with, and running it again is a click. Opening another project clears the
results. Stopping the server cancels a running batch.

## For developers

`src/studio/batch.py` plays the battles (`run_battle`, one per seed, in a pool of
worker processes) and `summarise` adds them up; `routes/batches.py` starts,
follows (server-sent events), cancels, exports and opens them. The battle of a
batch is the engine's `play_out` with the controller of each team, recorded by
the engine's `Recorder`: the battles in a batch are the same ones Play and the
replays run.
