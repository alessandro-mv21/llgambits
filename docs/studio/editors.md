# Editing content

A definition opens in an editor, in a tab of the centre area. The editor
shows what the definition does as sentences, and the **Properties** panel on
the right holds the form of the selected part. Every change is saved by itself
a moment later, and every change can be undone.

## The editor

From top to bottom, the tab shows:

- **Header**: the name (click it to select the whole definition), the save
  status, the kind, the id and the file, and **Rename**. Below, the
  description if it has one; for a unit model, a status, an element or a zone,
  its look as the board draws it, with **Edit look**
  ([Presentation](presentation.md)); the **summary** (one sentence on what the
  definition is and does; when it is incomplete, it says so), the reason a
  scenario is unplayable, and **Used by**, the definitions that name this one,
  as links.
- **Entries**: the lists of the definition that read as sentences, each with
  its own heading. Which lists depends on the kind:

  | Kind | Lists |
  |---|---|
  | Statuses, passives | modifiers, reactions |
  | Skills | effects, costs |
  | Zones | reactions |
  | Scenarios | units, reserve, objectives, direction (reactions) |
  | Unit models | none: skills, passives and resources are shown as chips |
  | Elements, resources | none: the form holds everything |

- **Chips**: for a unit, its skills, passives and resources; for a scenario,
  its variables. They are edited in the form of the definition.

An entry is one line: its number, then its sentence ("Deals Fire damage at 250%
of attack to an enemy.", for Fireball's one effect). An entry that cannot be
read as a sentence yet reads "Incomplete effect" in grey; one with a problem
also carries a red mark. Click an entry to select it: Properties then shows its
form.

Each list has an **Add** button (when an entry can be of several types, a menu
asks which), and each entry has **Duplicate** and **Delete**. To reorder, drag
an entry, or focus it and press Alt+Up or Alt+Down (Option on macOS), which
keeps the focus on the entry.

A scenario's tab adds a board with its tools, the units with the values they
inherit, and an outline: see [Editing a scenario](scenario-editor.md).

## Properties

With a tab active and its definition selected, the right panel is the form of
what is selected: the definition (**Definition**) or one entry (**Effect 2**).
The form is made from the content schema, so every field of every kind has a
control, with its help text under the label:

- whole numbers are text fields that refuse anything else, with the unit when
  there is one (`%`, `turns`, `cells`);
- a field that names other content (a status, a skill...) is a choice among the
  definitions of the project, shown by name;
- a field that can be empty has a clear button (**Clear**); a field that is
  one of several types has a menu of the types;
- lists and maps have add, remove and move controls.

A problem of a field appears under it, in red, with the words the engine uses.
Clicking a problem in the Problems panel opens the definition, selects the
entry and puts the focus on the field.

**JSON** in the panel's header switches the form to the JSON of the selected
part. It is a text area: what you type is taken as soon as it is valid JSON;
while it is not, a message says so and nothing changes. Use it for what the
form does not reach, or to paste.

### Widgets

Some structures have a control of their own instead of the generic fields:

- **Trigger** (a reaction's event). A menu of events in groups: Turns, Skills,
  Hits, HP, Statuses, Zones, Resources and Battle, with "Any event" first. The
  groups are the studio's own, to make the long list easier to scan: the
  engine's [event vocabulary](../engine/events-and-reactions.md) lists the
  events flat. Below the menu come the filters the chosen event takes (and a
  line saying so when it takes none). Changing the event drops the filters the
  new event does not take, and a note says which.
- **Condition**. A condition is a row: a type menu, then the fields of that
  type. A row of type *all* or *any* holds rows of its own, one level in, with
  **Condition**, **All group** and **Any group** to add one, and a remove
  button on each; an empty *all* always holds and an empty *any* never does,
  and the form says so. A row of type *not* holds one row. Changing an *all*
  into an *any* (or back) keeps its rows.
- **Recipients** (who an effect acts on). **To** chooses between the units in
  the area, the cells of the area and the user. For units, **Sides** are toggle
  buttons (what the units are to the user) and **Alive** is a choice between
  **Alive only** and **Alive or KO**: the field in the file is a yes/no, true
  meaning alive only. Choosing cells or the user removes Sides and Alive, and a
  note says so.
- **Reach and area** (for a skill). The maximum distance, the vertical range
  and the area side by side with a preview: a 9 by 9 grid with the user at the
  centre, the cells the skill can be aimed at shaded, and the area it covers
  when aimed at an example cell a few steps to the right. The preview is a
  drawing aid: a flat grid, with no obstacles and no elevation, so the
  vertical range is not shown. The engine decides what is really in reach.

## Saving

There is no Save button. About 0.4 seconds after the last change the studio
writes the file, and the status next to the name says **Saving…** and then
**Saved**. The file is written whole or not at all, so a crash cannot leave it
half-written, and in one fixed layout: keys in the order of the schema,
two-space indentation, short objects on one line, and fields that hold their
default left out. A file written by hand is therefore tidied the first time
the studio saves it, and only where its content changes afterwards.

A definition with problems is saved all the same, so work in progress is never
lost. The problems show in the entry, under the field and in Problems; and
because the project is checked as a whole, a skill that stops loading also
shows as a problem in the scenarios that use it.

Closing the tab or leaving the page saves what is pending first, so a reload
right after typing keeps the last change.

If a save fails (the disk is full, the file is read-only), the status says
**Not saved** and why, with **Try again**; the next change tries again too.
Like every request, a save is accepted only for the host names the server
answers to (see [Getting started](getting-started.md#the-server-and-its-options)).

Edits that no save is going to write (a save that keeps failing, or a file
that changed on disk and waits for your choice, see [When the file changes on disk](#when-the-file-changes-on-disk)) would be
lost with the tab, so closing it asks first: **Keep the tab open** (the
default) or **Close and lose the changes**. Closing the tab first tries to save
once more, and closes at once if that works. For the same reason the browser
asks for confirmation before the page is reloaded or closed while an editor is
in one of those states.

## Undo and redo

Each editor has its own history, kept while its tab is open (switching tabs
keeps it). **Ctrl+Z** (Cmd+Z on macOS) undoes, **Ctrl+Shift+Z** or **Ctrl+Y**
(Cmd+Shift+Z on macOS) redoes. The keys work from inside any field of the
editor, where they take the place of the browser's own undo.

A step is a change of the document, not a keystroke: typing in one field is one
step, as long as you keep typing within a second of the last keystroke. Adding,
duplicating, deleting and moving an entry are one step each. An undo is saved
like any other change, so the file follows it.

The history is not shared with library operations: renaming or deleting a
definition is not undone with Ctrl+Z (see below for the way back from a delete).

## When the file changes on disk

The studio [picks up changes on disk](workspace.md#changes-on-disk). For an
open editor:

- **Nothing pending**: the editor loads the file and a note says "The file
  changed on disk and was reloaded." The loaded file is a step of the history,
  so Ctrl+Z goes back to what was there before.
- **Edits pending or a save that found the file changed**: nothing is
  overwritten. A banner says "`<file>` changed on disk while you were editing
  it", autosave stops, and the status reads **Not saved**. Two buttons:
  - **Load the file** replaces the editor's document with what is on disk. Your
    edits stay in the undo history, so Ctrl+Z brings them back.
  - **Keep my version** saves your document over the file.

## Creating, copying, renaming, deleting

All of these are in the library: the **+** on a kind's heading (**New skill**,
for instance), the **Actions** button of a definition, a right click on it, or
the [command palette](shortcuts.md). The editor's header has
**Rename** too.

- **New**: the dialog asks for a name and shows the id it will have, made from
  the name (lowercase letters, digits and underscores); you can type another
  id. The file will be `content/<kind>/<id>.json`. The new definition is the
  smallest that loads without problems (a skill that does one damage, a unit
  with its base statistics) and opens in a tab.
- **Duplicate**: a copy with the id `<id>_copy` (and a number if that is taken)
  and the name "<name> (copy)"; it opens in a tab.
- **Rename** (F2): changes the id, and the file with it. **Check** shows, before
  anything is written, the files that refer to the old id and will be
  updated; **Rename** then does it, all of it or none of it. Files that are not
  valid content cannot be updated; those that name the old id are listed as
  keeping it. `presentation.json` is listed too: among the files that are
  updated when it has a look for the content, which moves to the new id, and
  among those that keep the old id when it is not valid JSON and names it. Names and sentences do not change: only the id and the places
  that name it. The tab follows the new id.

  The open editors of the definition and of the files to update are saved
  first, and the rename is refused, naming them, if one cannot be saved (a
  save written after the rename would put the old id back). The editors of the
  updated files then load them again with a new history: like the rename of
  the definition itself, the rewrite is not a step to undo.
- **Delete** (Delete): a definition that other definitions use cannot be
  deleted; the dialog lists them, as links, to change first. Otherwise the file
  moves to the project's trash, the tab closes, and a notice offers **Undo**.

### The trash

Deleted files are kept in `.trash/<kind>/<id>--<time>.json` in the project
folder, not erased. The **Trash** tab of the bottom panel lists them (kind,
name, when) newest first, each with **Restore**, which moves it back to its
place. A restore is refused when a definition with that id exists again:
rename that one first. Nothing empties the trash; delete the files in it to
free the space. The studio never loads files from the trash.

## Accent colours

The accent is the colour of selections, links and focus. It is chosen with the
squares in the top bar and is independent of the theme; see
[Theme and accent](workspace.md#theme-and-accent) for the presets and how to
add one.
