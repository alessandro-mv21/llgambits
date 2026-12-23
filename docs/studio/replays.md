# Replays

A **replay** is a battle written down so that it can be played again: the
scenario and what it uses, the seed, and every command the battle accepted. The
studio saves them in the project, checks them whenever you ask, and, when you
have changed the content, shows where a battle starts to go differently. This is
how a game designer keeps a regression test for a rule and sees what an edit
did to a battle that was fine yesterday.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/replays-dark.png">
  <img alt="The Replays tab, with one replay that is the same on its own content and diverges at command 1 on the current content" src="images/replays-light.png">
</picture>

## What a replay is

A replay is the file `replays/<name>.json` of the project. It holds:

- a **copy of the content** the battle used: the scenario and every definition
  it refers to, directly or through another one. Not their ids: the copy
  stays valid if the files change or disappear;
- the **seed**, which fixes every die of the battle;
- the **commands** the battle accepted, in order, whoever gave them (you, a
  controller), the ends of turn included. A command the rules refuse changes
  nothing and is not recorded;
- for the start and for each command, a **fingerprint** of the events it added
  to the log (a short digest of them: two runs that produce the same events have
  the same fingerprint);
- the **outcome**, if the battle had ended.

Playing a replay again means running its commands, in order, from the seed on
a copy of the content, and comparing the fingerprint of each step with the
recorded one. If they all match, the battle is the same, event for event. The
first one that does not is the **divergence**, and the replay says at which
command. Only the fingerprints are compared: the recorded outcome is not
checked on its own (a battle that ends differently has differing events first).
The format is described in [Contents, replays and the end of the
battle](../engine/content.md#replay).

The name of a replay is lowercase letters, digits and underscores, like the id
of a definition, and is also its file name. The file is the engine's own, so it
can be copied between projects, kept in version control or deleted by hand.

## Saving a battle

In Play, **Save replay** is on the playback row and, when the battle is over,
in the summary. It saves the battle **up to its cursor**: the commands up to
where you are, not those you went back from. The dialog proposes the scenario
id and the seed as the name (`two_vs_two_1`). A name that is already taken is
refused ("already exists"), and **Replace** then offers to overwrite it.

A battle that has not ended is saved as it stands, and its outcome in the
table is **Not ended**. That is a fine replay: it checks the first few
commands of a scenario.

## The Replays tab

The tab is in the bottom panel, in Design and in Play. It lists the replays of
the project with their scenario (by name), seed, number of commands and
outcome. A file in `replays/` that does not read as a replay is listed too, with
its problem in place of the columns; it can be deleted.

| Button | What it does |
|---|---|
| **Check all** | Plays every replay again, both ways (below) |
| **Check** | Does the same for one replay |
| **Open** | Makes the replay the battle of Play (below) |
| **Delete** | Asks first, then moves the file to the project's trash |

The results of a check are about the content as it was when you ran it, so an
edit to the project, or a change on disk, clears them.

### The two checks

A replay is checked twice, because two different things can change it. The
columns are **Own content** and **Current content**.

- **Own content** plays the replay on **its own copy** of the content. The
  content is the same as when it was recorded, so a difference can only come
  from the **engine**: a rule changed since. This is the regression test of the
  engine. It is what you want to see before and after you change the code.
- **Current content** plays the replay on **the project as it is now**,
  looking up the scenario by its id. A difference means that something you
  edited since matters to this battle: a number, a skill, a status the battle
  reaches.

Each cell says one of:

| Cell | Meaning |
|---|---|
| **Same** | The battle goes as recorded, event for event |
| **Diverges at command 7 (events differ)** | Commands 1 to 6 are the same; the 7th is accepted but has other effects. Commands are counted from 1 |
| **Diverges at command 7 (refused: ...)** | The rules now refuse the 7th command, with the reason in the engine's words (the unit lacks a resource, the target is out of reach...) |
| **At the start** | The start of the battle, before the first command, already differs (units, initial statuses, the first turn) |
| A problem in words | The replay cannot be played: for **Own content** its copy does not load; for **Current content** the project has no scenario with that id, or the scenario cannot be played (see [Playing a battle](playing.md#starting-a-battle)) |

The two columns together tell more than either:

| Own | Current | What it means |
|---|---|---|
| Same | Same | The battle still goes as recorded. Your edits do not reach it (or do not change it) |
| Same | Diverges | An edit changed this battle. If you meant it, save the replay again; if not, you found a side effect |
| Diverges | any | The engine plays this battle differently than when it was recorded |
| Same | A problem | The replay is fine, the project no longer has or cannot play the scenario |

A check only sees what the battle reaches. An edit to a skill nobody uses in
that battle, or to a number the dice never decide, leaves the replay the same:
that is not a hole in the check, it is the fact that the edit does not matter
to the battle. A replay is a test of one battle, not of the content.

### Replay with changes

Next to a **Current content** that diverges there is **Replay with changes**.
It plays the replay on the current content and puts the two versions of the
first command that differs side by side:

- the heading says **Command 7**, or **Start of the battle**;
- **Recorded content** lists the events that command had when it was recorded,
  **Current content** the events it has now, in the same words as the Play log.
  Differences are read directly: in the picture below, the same hit
  does 35 damage and leaves Paperina 65 hit points, against 130 damage and 0
  hit points on the current content, which also has a knock-out;
- if the current content **refuses** the command, a notice says why and the
  Current content list is empty (nothing happened);
- if nothing differs, the dialog says **No differences**.

**Keep playing** closes the dialog and makes the new battle the battle of Play:
the current content, two manual teams, the recorded commands as its history, and
the cursor **just before the command that differs** (or at the end if nothing
differs). Step carries out the recorded commands from there; giving a different
command instead replaces the rest, as always. Closing the dialog any other way
lets the new battle go.

The same button is in Play, in the summary of a finished battle and in the
notice "The content changed since this battle started"; there it replays the
battle **as it stands, up to its cursor**, so you do not have to save it first.

If the project has no scenario with the id of the replay's scenario, or that
scenario cannot be played, **Replay with changes** is refused and the dialog
shows why: there is nothing to play the commands on. Restore or fix the
scenario, or open the replay to look at it on its own content.

![Replay with changes at command 1: the recorded content lists a hit of 35 damage, the current content a hit of 130 and a knock-out](images/changes-light.png)

### Opening a replay

**Open** starts a battle on the replay's **own copy** of the content, with the
recorded commands as the history and the cursor at the start, and switches to
Play. Both teams are manual, because the commands are already written: Step
plays them one at a time, the log explains each one, and the marks let you go to
any of them. The header says `Replay <name>`. If the project has changed since
the replay was recorded, Play offers the usual **Restart on the new content**
and **Replay with changes**.

Open is for looking: it is the way to see the 45 commands of a battle that
someone else recorded, or your own of last week, without playing it again.

### Deleting

**Delete** moves the file to `.trash/replays/` in the project, with the time in
its name (`two_vs_two_1--<time>.json`). The trash panel of Design lists
definitions only: there is no restore button for a replay. To get one back, move
the file from `.trash/replays/` to `replays/` and remove the `--<time>` part of
its name.

## Using replays

- **Regression tests for the engine.** Save a few battles that exercise the
  rules you care about (a reaction, a charge, a zone), keep them in version
  control, and press **Check all** after every change to the rules: a column
  **Own content** that is not all **Same** says which battle, and at which
  command, the change touched. The example project ships four such replays, one
  for each reference battle ([the examples](examples.md)).
- **What did this edit do?** Save a battle, edit the content, press **Check all**
  and **Replay with changes**: the first command whose events differ is where
  your edit starts to matter.
- **Bug reports.** A replay is a complete, reproducible battle: send the file.
- **Looking at a battle again**, with **Open**.

## For developers

`src/engine/replay.py` writes and reads the file (`save_replay`,
`load_replay`), records battles (`Recorder`) and plays them again
(`check_replay`, on its own copy or on another catalog). The studio
(`src/studio/replays.py` and `routes/replays.py`) only calls them: it counts
nothing of its own, and the divergences, the events of both sides and the
battle it opens come from engine runs.
