# The example project

`examples/sampler/` is a finished project: nine scenarios, the content they
use, and a saved replay for each of four reference battles. It serves three
purposes: a place to look around (every kind of content, written the way the
engine reads it), a set of battles that exercise most of the engine's
mechanics, and a regression suite (below).

The studio puts a copy of it, named Sampler, in the projects folder at its
first start, and again whenever that copy is missing; **Copy the example** in
the project picker makes another one
([Getting started](getting-started.md#projects)). A copy, replays included, is
yours to change and the original stays as it is.

## Playing and opening them

- **Play** a scenario: in Play, choose it in **Scenario**, pick the
  controllers and start ([Playing a battle](playing.md)). `basic` on both teams
  watches it play itself.
- **Open a replay**: the **Replays** tab, in the bottom panel, lists the four
  replays by scenario; **Open** makes one the battle of Play, on its own copy of
  the content, and you can step through it, go back and read the log
  ([Replays](replays.md#the-replays-tab)). **Check all** plays them again on
  their own content and on the current one.
- **Run a batch** of a scenario to count its results
  ([Batch simulation](batch.md)).

## The small scenarios

Each one shows a single mechanic and is the quickest to understand.

| Scenario | Board | What it shows | Engine documents |
|---|---|---|---|
| `duel` (Duel without a grid) | none | A battle with no board: two `fighter`s, a basic attack, no movement, no facing | [space.md](../engine/space.md) |
| `two_vs_two` (Close quarters) | 5 x 4 | Four fighters with different skills: poison, a fire hit, a guard, a mark, a heal. Statuses that last a number of turns, an element, a heal that reaches anyone. The scenario of most of this guide | [resources-and-statuses.md](../engine/resources-and-statuses.md) |
| `wiegraf` (Behind Wiegraf) | 5 x 5 | Facing: the passive Exposed Flanks halves Wiegraf's dodge chance against a hit from the side and zeroes it from behind. Ramza has to walk around to get behind him | [hits.md](../engine/hits.md), [space.md](../engine/space.md) |
| `break_bar` (The break bar) | 2 x 1 | A named resource: Heavy Blow costs 2 AP and fills the boss's break gauge by 3; at 10 the passive Rottura stuns it for a turn and empties the gauge | [resources-and-statuses.md](../engine/resources-and-statuses.md) |
| `incendiario` (Incendiario and the marked boss) | 2 x 1 | The direction and status interplay: the boss is marked at the start (damage taken doubles until the first hit); Burning Mark burns what it hits when marked; below 50% HP, once, the boss speaks and gets Fury | [direction.md](../engine/direction.md), [events-and-reactions.md](../engine/events-and-reactions.md) |

## The reference battles

Four battles written after combats of other games, to check that the engine
can say what a real design needs. They are **adaptations, not copies**: names
are the design's own where they are proper names, the rest is English, and a
mechanic the engine cannot express is left out: the engine was not changed for
them. What each battle does not do is named, in three kinds:

- **Left out**: the engine cannot express it without a change.
- **Not shown**: the engine can, but this battle or its replay does not show
  it, with the reason.
- **Choices kept simple**: where the adaptation takes the easy way.

### `lampmaster`, a boss with a lamp puzzle (grid)

![The Play screen on the Lampmaster replay, the three lamps down and the boss's blade canceled](images/lampmaster-light.png)

Three heroes (Cannone, Ultima spiaggia, Incendiario) against the Lampmaster, on
an 8 x 3 board with three lamps. The boss charges Sword of Light, an attack on
the whole party; felling the lamps in the right order (sun, moon, star) cancels
the blade, and in the wrong order they light again.

| Mechanic | How it shows |
|---|---|
| Charged skill and interruption | Sword of Light is a charge (3 AP, area `all`); the order of lamps cancels it ([timeline.md](../engine/timeline.md)) |
| A puzzle written in the direction | A variable counts the lamps felled in order; a wrong lamp resets it, speaks and relights every lamp ([direction.md](../engine/direction.md)) |
| Pictos (passives) | Cannone: Glass Cannon, Immaculate, Augmented Attack. Ultima spiaggia: Energising Pain (AP back when hurt) and Defensive Mode (spends 1 AP to cut a hit by 30%). Incendiario: Burning Mark, Healing Fire, Energising Turn ([hits.md](../engine/hits.md)) |
| Boss phase | Under 50% HP, once: a line of dialogue and the Fury status |
| Free action | Free Aim, a skill that costs 1 AP and no turn, fells the lamps from range |

The replay (seed 3, 30 commands, victory on turn 13) fells the Starlamp first
(wrong: the lamps relight), then the lamps in order, cancels the blade, marks
and burns the boss, and ends with the boss phase and Defensive Mode at work.

How it is written, since it shows what the engine asks of such a design:

- The lamps are units of the opponent team with speed 0: the engine has no
  target that is not a unit, so a lamp is a unit that never acts. They are
  revived to relight.
- The order is a step counter driven by six reactions, one "right" and one
  "wrong" per lamp, using `not` and `=` because conditions have no `!=`.
- The relight block is written four times: once for the charge starting and
  once for each of the three wrong lamps, four triggers that share no list of
  effects. Inside each block there are three revives, one per lamp, because an
  effect has a single recipient.
- The puzzle relies on every listener's condition being read before any effect
  that fired runs: when the sun lamp falls, the "right" and the "wrong" reaction
  of the same lamp see the counter as it was, not as the other one changed it
  ([events-and-reactions.md](../engine/events-and-reactions.md), the drain loop).

Left out: the order of the lamps drawn by the dice ("a random value" effect,
[coverage.md](../engine/coverage.md), *Fuori perimetro*); the order is written
in the scenario, sun, moon, star.

Not shown: At Death's Door is on Ultima spiaggia, but the replay never takes
her under 10% HP, so it does not fire (a choice of the replay's length).

Choices kept simple: the boss phase gives Fury and a line, no new skill; the
blade-broken line and the cancel fire when the lamps fall in order even if no
charge is running.

### `e33_advanced`, break, shield and rank (no grid)

![The Play screen on the e33_advanced replay, the Sentinel's attack evaded and countered](images/e33_advanced-light.png)

Maelle, Verso and Lune against the Sentinel, a boss, with no board.

| Mechanic | How it shows |
|---|---|
| Characters' own resources | Lune gains a fire or an ice stain with Ember and Frost and spends one of each on Stain Burst. Verso's rank grows with the hits he deals, falls with the hits he takes, adds 15% damage per rank (`outgoing_damage`, base 100) and gives an extra turn at rank 3 |
| Turn order | Rush speeds Maelle up and moves her turn forward; Frost slows the Sentinel and delays its turn; the extra turn of Verso ([timeline.md](../engine/timeline.md)) |
| Shield with charges | The Sentinel starts with a Shield of 3 charges that cancels each hit and loses one; the first damage comes after it is gone ([hits.md](../engine/hits.md)) |
| Break | Breaking Blow fills the Sentinel's break bar by 5, but only if it has no Shield when the blow lands: the gain comes first in the skill and its condition reads the Shield before the damage takes a charge, so the blow that strips the last charge fills nothing ([resources-and-statuses.md](../engine/resources-and-statuses.md)). At 10 the passive Rottura stuns it, empties the bar, and its turn is skipped |
| Dodge and counter | Maelle's dodge chance is 50: evaded attacks are answered by a counter, and the last one finishes the Sentinel while its sweep still lands on the others |

The replay is seed 9, 33 commands, victory on turn 18.

Left out (agreed out of scope, [coverage.md](../engine/coverage.md)): Lune's
stain cap shared between colours (here two separate resources); a parry
distinct from the dodge.

Choices kept simple: Verso's rank goes 0 to 3 (the specification has 4; 3 brings
the extra turn into a short battle) and moves only with hits dealt or taken;
only the boss has a Shield, from the start; Lune has two stain colours, not
four; Frost is physical (no ice element).

### `fft_story`, height, facing and a boss with a story (grid with height)

![The Play screen on the fft_story replay, Thunder just cast and Ramza on the plateau](images/fft_story-light.png)

Ramza and Rafa against Wiegraf on a hill: an 8 x 5 board with a plateau of
level 4, ramps of 1 to 2 levels, and two squires waiting in the reserve.

| Mechanic | How it shows |
|---|---|
| Height and jump | Ramza's `jump` of 2 lets him climb a step of two levels; Rafa's jump of 1 does not ([space.md](../engine/space.md)) |
| Height advantage | High Ground: +25% outgoing damage when the bearer stands 2 or more levels above the other unit |
| Facing and dodge | Wiegraf's dodge chance depends on where the hit comes from: evaded from the front, landing from the side and the back |
| Charge-time spell | Rafa's Thunder is charged, other units play meanwhile, and it hits an area with a vertical range: Wiegraf, two levels above the aim, is not in it ([timeline.md](../engine/timeline.md)) |
| Reinforcements and dialogue | On the fourth turn of the battle a line is said and two squires enter from the right edge ([direction.md](../engine/direction.md)) |
| Boss phase and objectives | Under 50% HP: a line, Fury and a new skill, Holy Sword, given to Wiegraf. Victory when Wiegraf falls; defeat when Ramza or Rafa does |

The replay is seed 7, 32 commands, victory on turn 17.

Left out: the CT wait bonus and the Brave-based counter chance (outside the
specification, [coverage.md](../engine/coverage.md)); a charge time that comes
from a stat (the engine fixes it on the skill).

Not shown: jobs and MP (expressible, not modelled); Holy Sword's vertical and
radius area; a move or a Slash refused for height (a refused command is never
recorded, so a replay cannot show one; the tests pin the jump and height
limits); a charge dodged by moving away (`lampmaster` shows an interrupted
charge instead); the `protect` defeat does not fire in the replay (a test plays
it).

### `undertale_froggit`, a battle won without damage (no grid)

![The Play screen on the undertale_froggit replay, just after Compliment, with a line of the narrator](images/undertale_froggit-light.png)

Frisk against Froggit. Frisk can Attack, Compliment or Spare. Froggit has a
`mood` resource from 0 to 3; Compliment raises it by 1, and Spare makes Froggit
leave the battle (reason `spared`) only if its mood is at least 1. Three
reactions speak when a Compliment is paid, when a Spare is tried too early, and
on Frisk's turn after the mood has risen. The first two live in a passive of
Froggit's model (`froggit_replies`): its trigger asks that the bearer itself is
among the recipients of the skill (`recipient` with `relation: ["self"]`), so
each Froggit answers only for itself, and the condition of the second reads the
bearer's mood. The third stays in the direction of the scenario, because it
watches Frisk's turn and one named Froggit. The victory is that no opponent is
left on the field, killed or spared.

The replay (seed 1, 9 commands, victory on turn 5, nobody is KO) is the table
of the direction document's first example: Spare too early (the narrator says
so, Froggit stays), Compliment, Spare (Froggit leaves).

The replay has a single Froggit. Two of them in one battle are a test, not a
replay (`tests/studio/test_examples.py`): with both at mood 0, Spare on one is
refused by that one's passive alone, though the other's condition would hold;
then Compliment on the other is answered by the other's passive alone and raises
only its mood.

Not shown: Froggit killed instead of spared; the `frisk_down` defeat firing.
Out of scope by agreement: the minigame of dodging bullets.

## A regression suite

`tests/studio/test_examples.py` plays every replay of `examples/sampler/replays/`
again on the current content, and checks the mechanics each battle above shows
(a wrong order of lamps relights them, a charge is canceled, a shield absorbs
three hits, and so on). A change to the engine that alters a rule shows up
as a divergence at the command where it starts. When the divergence is the
intended result of a change to the content, record the battle again in Play with
**Save replay** under the same name ([Replays](replays.md)).
