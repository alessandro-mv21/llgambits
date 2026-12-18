# Presentation: how things look

The engine knows nothing about colours, shapes or pictures: a unit is its
statistics, a status is its modifiers. The studio gives each thing a **look**
so that a board can be read at a glance and a designer can tell Pippo from
Paperino without reading a name. Looks belong to the studio, not to the
engine: they live in their own file, `presentation.json`, next to `project.json`,
and changing one never changes how a battle plays out.

You never have to set a look. Every unit model, status, element and zone has a
**default** that is the same every time, so a project with an empty
presentation file draws a full board. You set a look only when you want to say
something with it: that the boss is a hexagon, that Burn is red.

## What a look is made of

### Tokens: units

A unit is drawn as a **token**, a shape with a ring around it:

| Field | Values | Notes |
|---|---|---|
| **Shape** | circle, square, diamond, hexagon, triangle | A shape for a class of unit is the cheapest way to read a board |
| **Colour** | any `#rrggbb` | The fill of the shape |
| **Icon** | one of the studio's icons | Drawn in the middle, in whichever ink (light or dark) reads best on the colour |
| **Initials** | up to 3 characters | Drawn in the middle when there is no icon |
| **Image** | one of the project's images | Replaces the icon and the initials, and is cut to the shape |

What shows in the middle is the first of image, icon and initials that is set. The
centre is decided as a whole by the closest layer that sets one of the three: a
scenario unit's centre replaces its model's, and a scenario unit that sets only
a colour keeps its model's centre. An image or icon the project or the studio
does not have counts as not set, but it still decides the centre, so it does not
fall back to the model's.

The ring is the unit's **team**, shown two ways so that colour is never the only
sign: a **solid** ring for the player's team and a **dashed** one for the
opponent's. A small notch on the ring points the way the unit faces; a unit
with no facing has no notch. Resting the pointer on a token on the board shows
the unit's name and team.

The look of a unit model applies to every unit based on it. A single unit of a
scenario can **override** it: in *Close quarters*, Pippo and Pluto share the
Fighter's look, and giving Pluto a triangle changes Pluto only. Shape and colour
are taken field by field. The middle is taken whole: if Pluto is given an icon,
the Fighter's image and initials no longer apply to Pluto, and the initials it
does not set are Pluto's own.

### Team colours

The two ring colours are a setting of the project: the player's and the
opponent's. Under each one the studio says how well it stands out against the
board: "On the board: 3.1:1 light, 4.6:1 dark" is the contrast ratio against
the board's colour in the light and in the dark theme. A ring should reach at
least 3:1 to be seen at all; when a colour falls below that in one of the
themes, the note says in which. They are changed in the
[project settings](#project-settings) or at the top of the Presentation tab.

### Zones and cells

A **zone** is drawn on each cell it covers as a translucent fill with an
outline, both in the zone's **colour**, and the fill is kept light so that the
elevation number and the unit on the cell stay readable. A look for a zone has
a **colour**, a **pattern** and an **icon**:

- **Pattern**: plain, hatch, dots or grid, drawn over the fill. The pattern
  tells two zones apart when colour alone is not enough, for instance to
  someone who does not see the colours.
- **Icon**: drawn in the corner of the cell, in the zone's colour.

Elevation and obstacles have no look to set: elevation is a tint of the board
that grows with the height, with its number in the corner of the cell, and an
obstacle is a solid cell. Both follow the theme.

### Badges: statuses and elements

A **status** or an **element** is drawn as a **badge**: a small label on a
colour, with an optional icon. A badge has a **colour**, a **label** of up to
4 characters and an **icon**. The default label is the first three letters of
the name: *Burn* is `BUR`, *Fury* `FUR`.

### Images

An image is a picture of the project's own: a PNG, a JPEG or a WebP, up to
2 MiB. Images are kept in the `assets/` folder of the project, and a look names
them by file name. When you add one from a file, the studio makes the name from
the file's name, in lower case with letters, digits, `-` and `_`: `Iron
Knight!.PNG` becomes `iron-knight.png`. If the project already has an image
of that name, the studio says so and offers **Replace** with that name: the
file is overwritten, and every token that shows it shows the new picture. An
image that the look names and the project does not have is shown as "Unknown
image" in the tab and is not drawn; the token falls back to the icon or the
initials.

### Icons

The studio carries a set of 76 icons (weapons and unit roles, armour,
creatures, elements and magic, statuses, terrain and zones), picked by name from a searchable grid. They are drawn in the
colour of the text around them, so they follow the theme. See
[Credits](#credits) for where they come from.

## Defaults

A field you do not set is decided from the thing's id and name, the same way
each time, so a board does not change colours between sessions:

| Field | Default |
|---|---|
| Token shape | Goes through the five shapes in the order of the library's unit models, so that neighbours differ |
| Token and badge colour | One of the studio's palette, picked from the id |
| Initials | From the name of the unit (a scenario unit's own name, else its model's): the first letter of each of the first two words, in capitals, or the first two letters of a name of one word. *Iron Knight* is `IK`, *Pippo* is `PI`, *Pluto* is `PL` |
| Badge label | The first three letters of the name, in capitals |
| Zone | A plain overlay in a colour picked from the id |
| Icon, image | None |

The shape and the colour come from the unit model, so Pippo and Pluto, both
fighters, look alike except for their initials, which come from their own
names. A unit that is not based on a model is a circle, with the colour that
its id gives. Whatever you set in the Presentation tab, for the unit or for its
model, wins over the default.

## The Presentation tab

The **Presentation** tab edits the whole file. Open it from the command
palette (Ctrl+K, **Edit presentation**), or with **Edit look** in the header of a
unit model, a status, an element or a zone, or at the top of a scenario unit's
table of values: the tab opens, and the row of that look is brought into view
with its first control focused.

From top to bottom, the tab has:

- **Teams**: the two ring colours.
- **Unit models**: one row per model of the project.
- **Scenario units**: one row per unit of each scenario, to override its
  model's look. The unit's model is shown with it.
- **Statuses**, **Elements** and **Zones**: one row per definition.
- **Not used**, when the file has looks for things the project no longer has,
  such as a status you deleted: they come back by themselves if the
  thing does, and each has **Remove** to take it out of the file.

Each row has a preview of the look, drawn as it appears on the board, and one
control per field. A field you have not set says **Default**, with the value
the default gives; a field you have set has **Use the default** next to it,
which takes it out of the file. Only the fields you set are written, so a look
that is all defaults is no entry at all.

Edits are saved by themselves, like content (see [Saving](editors.md#saving)),
and have their own history: Ctrl+Z in the tab undoes the last look you changed.
The team colours are the exception: they are saved with the project settings,
and Undo does not cover them.

Renaming a definition moves its look with it, so that a renamed status keeps
its colour; a deleted one leaves its look in **Not used**. The id of a unit
inside a scenario is the exception: it is edited in the scenario's form, not
renamed, so the look of the unit under its old id goes to **Not used**, from
where **Remove** takes it out, and the unit starts again from its model's look.

### When the file has problems

`presentation.json` can be written by hand, or by another version of the
studio. When some of it cannot be read (a colour that is not `#rrggbb`, an
unknown shape, a name that is not an id), the tab lists what and where, and
**does not edit**: the fields are disabled, because a save would drop what the
studio could not read. **Edit anyway** turns the fields on; the next save then
writes only what was read. Fix the file by hand instead if you want to keep
the rest.

## Example: giving the boss a presence

In the example project, the scenario *Incendiario and the marked boss* has two
units: Incendiario, and the Boss, who has no model. To make the boss read as the
boss:

1. Open **Edit presentation**, and find *Boss* under **Scenario units**, in
   *Incendiario and the marked boss*.
2. Set its **Shape** to hexagon and its **Icon** to `skull-crossed-bones` (search
   "skull" in the picker).
3. Open the scenario: the boss is a hexagon with a skull, with the dashed
   ring of the opponent, and Incendiario keeps his own default circle and
   solid ring.

The file now holds, in essence, one entry under the scenario and the unit:

```json
{
  "scenario_units": {
    "incendiario": {"boss": {"shape": "hexagon", "icon": "skull-crossed-bones"}}
  }
}
```

## Project settings

The **project settings** are the name of the project, the **seed**, and the
two team colours. Open them by clicking the project's name at the top left, or
with **Project settings** in the command palette. The seed is the whole number
that seeds the random numbers of the simulations: the same seed and the same
content give the same battle. They are saved in `project.json` when you press
**Save**, and **Cancel** leaves them as they were. The name is 1 to 80
characters.

## Credits

The icons come from [game-icons.net](https://game-icons.net), under the
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) licence. The licence
asks that the authors are credited, and the studio does it in **Credits** in
the command palette, which lists every icon under its author. The authors are:

| Author | Icons |
|---|---|
| Carl Olsen | 3 |
| Delapouite | 27 |
| Lorc | 40 |
| Sbed | 4 |
| Skoll | 1 |
| Willdabeast | 1 |

If you ship a game that uses these icons, credit the same authors and name the
licence there too. The list of icons the studio carries, with each one's author,
is `studio/scripts/icons.list`.
