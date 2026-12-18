# Editing a scenario

A scenario is a battle: who fights, where, and what happens around the fight.
It opens like any other definition (see [Editing content](editors.md)), and its
tab has three extra things: a **board** to build and to place units on, the
**values of each unit** with where each one comes from, and an **outline** in
the left panel. This page follows the example project's *Close quarters*, a
5 by 4 board with two units per side, and its *Incendiario* scenario for the
direction.

## The tab, from top to bottom

- The header, as for every definition. Its summary reads as a sentence:
  "A battle on a 5 by 4 board with 4 units that ends in a draw after 1000
  turns."
- The **Board** switch, then the board with its tools, or two rows of cards
  when the switch is off ([Battles without a grid](#battles-without-a-grid)).
- **Not on the board**: the units that have no cell.
- The lists of the scenario, each with its own heading: **Units**, **Reserve**,
  **Objectives** and **Direction**. They work like the lists of every other
  definition: an entry is a sentence, **Add** makes a new one, an entry can be
  duplicated, deleted and moved with Alt+Up and Alt+Down.

The **outline** sits in the left panel, under the library, while a scenario is
the active tab. It lists the units, the reserve, the objectives and the
direction, one line each. Click a line to select that entry: Properties shows
its form, and the board marks the unit. The outline is the shortest way to
reach a unit that is hard to hit on the board, or to jump to the tenth
reaction of a long direction.

## The board

The board is a grid of cells, `x` to the right and `y` downwards, the cell at
the top left being 0, 0. A new board is 8 by 6. Four tools build it; the buttons
above the board choose one, and the **Width** and **Height** fields change its
size.

| Tool | What it does on the cells it passes over |
|---|---|
| **Select** | Selects a unit, moves it, turns it. Paints nothing |
| **Elevation** | Sets the cell's height to the value of the tool: 0 to 9, typed in the field or with the keys 0 to 9 |
| **Obstacle** | Puts an obstacle on the cell, or takes it away |
| **Zone** | Puts the zone chosen in the menu on the cell, or takes it away, for the number of **Turns** typed there; empty means the zone stays |

Pressing 0 to 9 anywhere on the board (not while typing in a field) chooses
the elevation to paint and switches to the Elevation tool. **Escape** goes back
to Select.

What each thing means in the battle is in the engine's rules for
[space](../engine/space.md): a unit crosses at most as many levels in one step
as its *jump*, an obstacle can never be entered, a zone acts on the cell it
covers, and a zone placed for a number of turns disappears after them. An
elevation of 0 is the ground. The file holds the height of every cell, row by
row, and a board where every cell is at 0 has no elevation in it at all.

### Strokes

Press on a cell and move over others to paint a line of them in one stroke;
let go to end it. Elevation always paints its value. For the obstacle and the
zone, the **first cell decides** what the whole stroke does: starting on a cell
that has none puts them on every cell the stroke touches, starting on one that
has it takes them away from every cell. So dragging across a mixed row never
flips cells back and forth.

A zone is one per cell: placing a different zone on a cell replaces the one
that was there.

With the keyboard, click the board or Tab to it, then use the arrow keys to
move the cursor (the first arrow puts it on 0, 0). Enter or Space on a cell
paints it, and holding the key while moving with the arrows paints a stroke.

**A stroke is one step of the undo history**, and so is a key held down:
Ctrl+Z takes back the whole line of cells, not the last cell of it. In the
example, painting elevation 2 across the top row, then a 1 along the bottom,
needs two Ctrl+Z to go back to a flat board.

**Escape does not undo a stroke.** It ends the stroke where it is: the cells it
has painted stay, as one step of the history, and the tool goes back to Select.

### Changing the size

Change **Width** or **Height** (Enter or leaving the field applies it). The
elevation keeps its cells, and the new cells are at 0. Obstacles and zones that
end up outside the new board are dropped, and a line under the tools says so:
"Dropped 1 obstacle outside 3×4". **Units are never dropped**: one that is now
outside the board shows in *Not on the board* marked "outside the board", and
keeps its position in the file, so that making the board larger again puts it
back where it was. One Ctrl+Z undoes the resize, and gives back what it
dropped.

## Units on the board

Each unit is a token on its cell: its look (see [Presentation](presentation.md)),
a ring in its team's colour (solid for the player, dashed for the opponent) and
a small notch on the ring that points where the unit faces.

- **Select**: click the unit. Properties then shows its form, with the values
  and their sources ([below](#where-a-units-values-come-from)).
- **Move**: drag the token to another cell. Or press Enter on the unit's cell
  to pick it up (the line under the board says "Placing Pippo"), move the
  cursor with the arrows and press Enter on the cell to drop it. Escape gives
  it up.
- **Turn**: Shift and an arrow key face the selected unit that way. The small
  handle at the corner of the unit's cell, and the **Facing** button under the
  board, turn it a quarter clockwise each time. **Face the nearest enemy**
  takes the facing away again: a unit with none turns on its own.
- **Switch team**: the **Team** button under the board, or the key T. The
  token's ring changes with it.

A unit can be put on a cell that is taken, or on an obstacle: the studio does
not forbid it, and the engine reports it as a problem, which shows in
Problems and in the unit's entry.

The units that have no position wait in **Not on the board**, one button each.
Click one, then click a cell to place it; or, with the focus on the board, move
the cursor to a cell and press Enter. Units of the
**Reserve** have no cell either, because they enter the battle later; they are
edited in the Reserve list. A scenario that has a reserve **must write its
objectives**: the default ones would end the battle before the reinforcements
come in, so the scenario does not load without them (the problem reads
"reserve needs objectives").

### Example: high ground on Close quarters

On *Close quarters*, Pippo and Pluto stand at 1, 1 and 1, 2, face to face with
Paperina and Paperino at 2, 1 and 2, 2. To give the player a ridge to shoot
from and the opponents a wall at their back:

1. Choose **Obstacle** and drag down the column x = 3 from y = 1 to y = 2.
2. Choose **Elevation**, press 2, and drag along the top row from x = 0 to
   x = 2.
3. Press Escape, drag Pluto to 0, 0, then press Shift and the right arrow to
   face him towards the fight.

The ridge is two levels up: a unit whose *jump* is 2, as the fighter's is, can
climb it in one step, and one with less cannot. The three make four steps to
undo (the wall, the ridge, the drag and the turn), and the file holds all of
them.

## Where a unit's values come from

A unit of a scenario is often only a name, a team and a model: *Pippo* is based
on the unit model *Fighter* and replaces just his skills. When a unit is
selected, Properties starts with a table of **every value the unit has**, and
for each value where it comes from:

| Source | Means |
|---|---|
| **set here** | The scenario's entry for the unit gives it |
| **from the model** | The unit's model gives it, and the scenario leaves it alone |
| **every unit has it** | The project gives it to all units, such as the action points every unit has |
| **default** | Nobody gave it, so it is the engine's default |

On Pippo, *Attack* reads 20, *from the model*; *Skills* reads "Attack, Poison
dart, Guard, Heal", *set here*, because the scenario picks his skills.

To make a value the unit's own, open the matching field in the form below the
table. The stats, for instance, are under **Stats**: **Set** makes the section,
and every statistic that has a value there replaces the model's, one by one.
Set Pippo's attack to 35 and the table says "35, set here" for the attack,
while his defence stays "from the model". A value that is set here and that
the model also gives shows **Use the model's**: it takes the replacement out of
the file, and the attack is again 20, from the model. A value the model does
not give has no such button: there is nothing to go back to, and clearing the
field in the form is how it is removed.

The point of the table is to answer "why is this unit like this?" without
opening the model and the scenario side by side, and to change a model
knowing which scenarios will follow it: only the units whose value says *from
the model*.

**Edit look** at the top of the table opens the unit's look in the
[Presentation tab](presentation.md#the-presentation-tab).

## Battles without a grid

Some battles do not need a board, such as a duel of menus or a test of a
rule. Turn the **Board** switch off to make one: the studio asks first, because
the positions, the elevation, the obstacles and the zones of the board are
dropped. **Keep the board** leaves everything as it was.

Without a board, the units show as **two rows of cards**, **Player** above
**Opponent**, each card with the token, the name and the unit model. Click a
card to select the unit, and the outline and the table of sources work as
before. A unit with a skill that needs a grid (a ball or a cross area, an
effect on cells) makes the scenario unplayable, which the header says; the
[engine's space rules](../engine/space.md) compare the two ways.

Ctrl+Z brings the board back, with every unit on its cell. Turning the switch
on again later gives a new empty board of 8 by 6, with every unit in *Not on
the board*.

## The direction

The rest of the scenario is its direction: what happens around the units. These
are the same lists and forms as everywhere else in the studio; what they mean
is explained in [the engine's direction](../engine/direction.md).

- **Variables**: numbers of the battle by name, with their starting value, in
  the scenario's form (click the scenario's name to see it). A reaction can
  test and change them: a "phase" of a boss, or a count of dialogues already
  seen.
- **Turn limit**: the number of turns after which the battle ends in a draw;
  1000 when left alone.
- **Reserve**: units that start outside the battle and enter it through an
  *enter* effect, such as reinforcements. A scenario with a reserve must write
  its objectives (see [above](#units-on-the-board)).
- **Objectives**: what counts as victory, defeat or a draw, each with the
  text the player reads. A scenario with none has two: victory when the
  opponents are out, defeat when the players are. A team is **out** when it
  has no boss on the field; a team with no boss at all is out when it has no
  unit on the field. So a boss that is knocked out ends the battle even if its
  team has other units standing.
- **Direction**: reactions of the scenario itself, which have the same trigger,
  condition and effects as a skill's or a status's. The effects include
  **dialogue**, whose lines say who speaks and what.

In *Incendiario*, the direction has two reactions: "When the battle starts,
applies Mark to boss permanently", and "When something happens, if boss is on
the field, boss's HP is above 0 and boss's HP is below 50%, boss says "You
will regret this!" and applies Fury to boss permanently, at most once per
battle." The second is a boss phase with a line of dialogue, written as one
sentence; a click on it selects it, and the form shows its trigger, its
condition and each of its effects, including the lines of the dialogue.

### Example: extending Incendiario

*Incendiario* has no variables, no reserve and no turn limit of its own, so
each is a small addition to try:

- **Turn limit**: set it to 12 in the scenario's form. If neither side has won
  by the end of turn 12 the battle is a draw, which makes "burn the boss before
  turn 12" a goal worth designing for.
- **Variables**: add `phase`, starting at 0. A second reaction, "when the boss's
  HP falls below 50%, set `phase` to 1", lets later reactions ask "if `phase`
  is 1" instead of repeating the HP test.
- **Reserve**: widen the board to 3 by 1, so that there is a free cell, and add
  a unit to the Reserve list: named "Guard", of the player's team, and an
  instance of the unit model *Fighter* (a grid needs every unit to have a
  movement range, which a unit written in full would have to set itself, and
  the model gives it). A reserve unit has no position. The Problems panel then
  says "reserve needs objectives": add a victory objective ("the boss is not on
  the field") and a defeat one ("Incendiario is not on the field"), and it goes.
  Then add a reaction "when the battle starts, Guard enters on cell 2, 0":
  Guard waits off the board until then.
