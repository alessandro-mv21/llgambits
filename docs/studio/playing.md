# Playing a battle

The **Play** button in the top bar switches the studio from editing to fighting.
The same scenario you edited on its board is played here, by you, by a
controller or by both, and every command is explained: what it would do before
you choose it, what it did after, and why. Nothing you do in Play changes the
project; the battle lives on the server and is forgotten with the project.

The example project's *Close quarters* (5 by 4 board, two units a side) and
*Duel without a grid* are the ones used below.

## Starting a battle

Play opens on **New battle**:

- **Scenario**: the scenarios of the project. One that cannot be played (it has
  problems that stop the engine) is greyed, with the reason beside it.
- **Seed**: the number that fixes every die of the battle. It starts as the
  project's seed. The same scenario, seed and controllers always give the same
  battle, command by command.
- **Player** and **Opponent**: who commands each team. **Manual** waits for you;
  any other name is a controller registered in the engine (the example has
  `basic`, which attacks the first enemy it can reach, else walks towards the
  nearest one, else ends the turn). Manual for both teams is a hot-seat game;
  controllers for both is an autobattle to watch.

**Start battle** begins it. **New battle**, in the header of the screen, goes
back here; the battle in progress is dropped. Switching to Design and back keeps
the battle where it was.

## The screen

From top to bottom, left to right:

- The **header** names the scenario, the seed and the controllers.
- The **turn strip** is the order of play: the unit in turn (outlined), then who
  comes next, as far as the engine can tell. An hourglass marks a skill being
  charged: it will act at that point of the order, on its own. "Turn 1 of 1000"
  is the battle's turn counter against its limit.
- The **stage** is the board with the units on it (a token with its team ring,
  hit points, resources and statuses), or, for a scenario without a grid, two
  lists of units with the same information. KO units stay where they fell.
- The **command bar** offers what the unit in turn can do (see below). When a
  controller is due it says so instead.
- The **playback row** has Run/Pause, the speed, Restart and the time controls.
- The **side panel** has the **Preview** of the command you are aiming and the
  **Details** of the selected unit or cell.
- The **log** at the bottom lists everything that happened, command by command.

When the battle ends, the command bar is replaced by its **summary**: the
result (victory, defeat, draw, interrupted), why, how many turns, and which
objectives held. **Restart battle** plays the same scenario and seed again.

## Commands and the preview

The unit in turn, when its team is manual, is commanded from the bar:

| Button | Key | What it does |
|---|---|---|
| **Move** | `M` | Shows the cells it can reach. Hover one to see the path it will take; click to walk there. A unit moves once a turn, and the button is disabled when there is nowhere to go |
| A **skill** | `1` to `9` | Shows the cells (or units) the skill can be aimed at. Hover one: the whole **area** and the units it will reach are marked, and the Preview fills in. Click to use it |
| **End turn** | `E` | Asks which way the unit will face when the turn ends (arrow keys or buttons; `Enter` keeps the current facing), unless only one facing is possible |

A skill that cannot be used is disabled and says why on hover (for example
"Not enough AP"): the reason is the engine's, the studio does not compute it.
`Esc` drops the choice.

Without a chosen command, clicking a unit or a cell only **selects** it for the
Details; a click never uses a skill by accident. On a scenario without a grid
there are no cells: aim a skill by clicking the name of a unit in the list.

The **Preview** is the engine playing the command on a copy of the battle:

- **Recipients**: who it will reach, and from which side (front, side, back).
- **Hit points**: each unit's hit points before and after, and whether it is KO.
- **Hits**: each hit the command makes, with the chances the engine will use
  (dodge, critical).

The copy plays with **neutral dice**: every chance below 100% fails (so no
critical hit and no dodge unless they are certain) and the damage roll is 100.
The preview is therefore the baseline of the command, not a prediction of the
dice: if the attack has a 10% chance of a critical hit, the preview shows the
ordinary damage and lists the 10%, and the real command may well do more. The
chances are the reason to read the Hits section.

The **Details** panel shows the selected unit: hit points, resources, statuses
(with turns and charges left), and every statistic. Click a statistic to open
its **breakdown**: the base value and each modifier that changed it, in order,
and the limit that clamped it if there was one. A selected cell shows its
elevation, obstacle and the zones on it.

## What you see happen

After a command, the board shows it for a fraction of a second, on top of the
new state: a unit that moves crosses its cells one at a time, damage and healing
float over the unit as numbers, a hit flashes its target, an evaded hit floats
"Miss". It is only for readability: the state is already the new one, and
nothing waits for the animation.

- Any key press or click ends the animation at once.
- The **Speed** menu is the pace of automatic play and of the animation:
  **Normal**, **Fast** or **Off** (no animation, and automatic play does not
  wait between commands).
- If the system asks for reduced motion (`prefers-reduced-motion`), the
  animation is off whatever the speed.
- Going back or jumping in the history does not animate.

A command that makes someone **speak** (dialogue in the scenario's direction)
shows a speech panel over the stage. Click it or press `Enter` to go on; while
the battle plays itself it goes away by itself, after a longer pause than
other commands.

## The log

The log lists the battle one command at a time, grouped by turn: "Turn 3 ·
Pluto", then each command, then the events it caused: skill used, damage taken,
statuses applied, hits concluded. What a **reaction** does is nested under the
event that set it off, next to the report of the reaction.

- Click an event to open its data (cause, subject, the amounts, the hit with
  its chances and direction); the unit it is about is selected.
- Click a command to **go to the state right after it**.
- **Show log-only events** adds what only the log tells (reactions blocked,
  effects skipped); **Unit** and **Event kind** filter. What a filter hides
  leaves its children in place.

## Playing by itself, and time travel

A controller commands the unit in turn when it is its turn; the screen then
says "A controller commands the unit in turn." and you move on with:

- **Step** (`Space`) carries out one command: the next one of the history if
  you went back, else the controller's.
- **Run** plays by itself, waiting between commands as the speed says; **Pause**
  stops it. It also stops when a manual team has to command, when the battle is
  over and when something fails. **Run to the end** (the last button of the
  time controls) does the same in one go, without watching.
- **Back one command** (`Z` or `Backspace`), **Back to the start**, and the
  row of marks (one per command) go to a point of the history; the current
  mark is highlighted. Going back is an *undo* that remembers: the commands
  stay and **Step** carries them out again.
- **Giving a different command** when you are back in the past replaces
  everything after that point.

This is how you test a rule: go back to a turn, try the other skill, compare.
Everything is deterministic, so the same commands always give the same battle.

### When the project changes

If you edit the content in Design while a battle is open, the battle keeps the
content it started with (otherwise the numbers under your feet would change)
and says **The content changed since this battle started**.
**Restart on the new content** plays the same scenario and seed again with the
edits. **Replay with changes** plays the battle as it stands, up to where you
are, on the new content, and shows the first command that now goes differently
(see [Replays](replays.md#replay-with-changes)).

## Saving a battle, and playing many

**Save replay** (on the playback row, and in the summary of a finished battle)
writes the battle up to the cursor as `replays/<name>.json`, a replay that can be
checked, opened and replayed on changed content later; the name starts as the
scenario and the seed. The **Replays** tab of the bottom panel lists them, and
opening one makes it the battle of this screen, with its commands as history
(both teams manual) and the header saying where it comes from. It is all in
[Replays](replays.md).

The **Batch** tab plays a scenario for many seeds with controllers on both
teams and counts the results; **Open** on one of its battles shows it here, with
the header **Batch <scenario>, seed N**. See [Batch simulation](batch.md).

## Keyboard shortcuts

Press `?` anywhere outside a text field for the same list inside the studio,
`Esc` closes it. The shortcuts of Play:

| Keys | What they do |
|---|---|
| `?` | Show this list of shortcuts |
| `Ctrl+K` or `Cmd+K` | Open or close the command palette |
| `Esc` | Close a dialog, the palette or this list |
| `M` | Choose Move, on a battle with a board |
| `1-9` | Choose the skill of that number on the bar |
| `E` | End the turn of the unit in turn |
| `Esc` | Drop the choice made on the bar |
| `Arrows` | Choose the facing, when the turn ends |
| `Enter` | Keep the current facing; go on from a line of dialogue |
| `Space` | Carry out the next command (Step) |
| `Z` or `Backspace` | Go back one command |
| `Any key` or `Click` | Cut short the animation going |

The shortcuts of Design are in [The workspace](workspace.md); all of them,
Play's included, are in the `?` list. The list is one data file of the studio
(`studio/src/lib/workspace/shortcuts.ts`), which the overlay shows and a test
keeps in step with this page.

## Registering a controller

For developers: a controller is a function from the state of the battle to the
command of the unit in turn.

```python
Callable[[BattleState], Command]
```

`CONTROLLERS`, in `src/engine/controller.py`, is a dictionary from the name a
controller goes by to the function:

```python
CONTROLLERS: dict[str, Callable[[BattleState], Command]] = {"basic": choose}
```

Add an entry and the name appears in the **Player** and **Opponent** menus of
New battle, and is accepted by the battle routes of the server. A controller:

- is asked for one command at a time, for the unit in turn (`state.turn.unit`),
  as often as that unit has commands to give; it ends a turn with an
  `EndTurnCommand`;
- must answer with one of the **legal** commands (`legal_commands(state)`).
  Anything else raises `IllegalCommand` and the battle stops with that error;
- reads the state and nothing else: it should roll no dice and keep nothing
  between calls, so that the same state always gives the same command. That
  is what makes a battle with controllers reproducible from the scenario and
  the seed, and what a replay checks.

`choose`, the `basic` controller, is the model: its module docstring describes
its three rules with a worked example. A function written for a new idea
(always attack the weakest, always heal below half) is a few lines on top of
`legal_commands`, `recipients_for` and the unit states.
