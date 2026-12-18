# The workspace

Opening a project shows the workspace. The **top bar** has the project name
(a button: it opens the [project settings](presentation.md#project-settings)),
the Design / Play switch (Play swaps the four areas below for the battle screen;
the battle stays while you go to Design and back, and ends when you restart it,
start another or close the project), the
command palette button, the shortcuts button (`?`), the theme (system, light, dark), the accent colour
and Close project, which goes back to the picker. The server keeps the project
open; closing only leaves the page.

Below it, four areas:

- **Library**, on the left: every definition of the project. While a scenario
  is the active tab, its outline is under the library
  ([Editing a scenario](scenario-editor.md#the-tab-from-top-to-bottom)).
- **Centre**: the open definitions, one tab each, each an editor (see
  [Editing content](editors.md)), and the **Presentation** tab, which edits
  how things look ([Presentation](presentation.md)).
- **Properties**, on the right: the form of what is selected in the active
  editor, or, for a definition picked in the library, what it uses and what
  uses it.
- **Problems**, at the bottom.

Drag a divider to resize an area, or use the keys (see below). The sizes are
remembered per project. So are the open tabs, for as long as the browser tab
lives (a reload keeps them).

## The library

The library lists the eight kinds of content in the engine's order: Elements,
Resources, Statuses, Passives, Skills, Zones, Unit models, Scenarios. Each kind shows
how many definitions it has. A definition is shown by its `name` and its id in
monospace (by the id alone when the file has no name), sorted by name.

- A red number marks a file with problems, with how many.
- A scenario that cannot be played is marked **Unplayable**: its file or
  something it refers to does not load. The reason is the tooltip, and the
  definition view states it in its header.
- **Search** keeps the definitions whose name or id contains the text, ignoring
  case. **With problems** keeps only those with problems. The counts then
  show the matches.

Click a definition to select it (Properties follows). Double click, or press
Enter, to open it in a tab.

Each kind has a **+** button for a new definition, and each definition an
**Actions** button, with Open, Duplicate, Rename and Delete; a right click, or
Shift+F10 (or the Menu key) on a focused definition, opens the same menu. F2
renames the focused definition and Delete deletes it. These and the trash are
described in [Editing content](editors.md#creating-copying-renaming-deleting).

The library is a tree for assistive technology and the keyboard: Up and Down
move, Home and End go to the first and last, Right opens a kind or moves into
it, Left closes a kind or goes up to it, Enter opens a definition (or opens and
closes a kind), Space selects.

## The definition view

A tab is the editor of one definition: header with its name, kind, id and file
(for a scenario that cannot be played, also "Unplayable:" and why; when the
reason starts with the file of another definition, that file is a link that
opens it), a summary sentence and "Used by", then its entries as sentences.
[Editing content](editors.md) describes it.

A definition is opened once: opening it again selects its tab.

A file that is not a JSON object (for instance one cut short by another
program) cannot be edited: its tab shows the problems and the file's text as it
is, and the studio loads it again when it changes on disk.

## Properties

The panel follows the active tab. While the tab's definition is selected, it is
the form of what is selected in the editor (see
[Editing content](editors.md#properties)); for a unit of a scenario it starts
with the table of its values and where each comes from
([Editing a scenario](scenario-editor.md#where-a-units-values-come-from)). When you pick another definition in
the library without opening it, it describes that one instead: **Uses**, the
definitions it names, and **Used by**, those that name it. They are links that
open the other definition. A name the project does not have is shown as "not in
the project". "Used by" is filled even for a file that does not load, so you
can see what a broken file affects.

## Problems

The bottom panel lists the problems of the whole project: file, field and
message, ordered by file then field. The tab shows the count. Click a row (or
press Enter on its file name) to open that definition, select the entry the
problem is about and put the focus on its field. Problems in files that are
not definitions, such as `project.json`, are listed but go nowhere.

The panel's second tab, **Trash**, lists the deleted definitions, which can be
restored ([Editing content](editors.md#the-trash)).

## Changes on disk

You can edit the project's files with any other program, and the studio
follows. While its page is visible it asks the server every 2 seconds whether
the project changed (`project.json`, or a `.json` file in a kind's folder:
added, deleted or modified). When it did, the library, the problems and the
open definitions are loaded again and a quiet note says "Files changed on disk:
reloaded". Tabs of files that are gone are closed, and the note says which.
When the page becomes visible again the studio checks at once.

The check compares two things: the project's revision (a counter that grows
with each change on disk) and its folder. A different folder means the server
now has another project open, for instance because another browser tab opened
it: the studio then starts over with that project, even when the revision is
the same number (every project's revision starts at 1).

If the server forgets the project (it restarted, so no project is open), the
studio goes back to the project picker and says so, with a "Reopen" button for
the project it had. It never reopens on its own. When the server cannot be
reached for three checks in a row, a quiet note says "Lost contact with the
studio server"; it goes away when the server answers again.

A file that stops being valid does not disappear: it stays in the library with
its problems. What happens to an editor that is open on a file that changed
is in [Editing content](editors.md#when-the-file-changes-on-disk).

## Theme and accent

The theme and the accent are independent, and both are remembered in the
browser. The accent is a row of small squares in the top bar, next to the
theme buttons; the current one has a dark frame, and the name of each shows as
a tooltip. Click one, or focus the row and use the arrow keys, which move to
the next square and choose it.

The presets (each has a light and a dark value, chosen so that accent text
meets WCAG AA, 4.5:1, on the paper, surface and sunken colours):

| Name | Light | Dark |
|---|---|---|
| Vermilion (default) | `#b53b0b` | `#ec7a45` |
| Ochre | `#8a5a00` | `#e0a83a` |
| Teal | `#0f6b6b` | `#4fb3a9` |
| Cobalt | `#1d4ed8` | `#7ea6f6` |
| Plum | `#8a2c6b` | `#d688bf` |
| Graphite | `#3d3833` | `#d9cfc0` |

To add or change a preset, edit `ACCENTS` in `studio/src/lib/palette.ts` and
mirror it in `studio/src/lib/styles/tokens.css` (one block per accent and
theme); a test fails if they differ or if a pair falls under 4.5:1. The
"system" theme is resolved in script to a concrete light or dark before the
accent applies, so the accent works the same in every theme mode.

## Keyboard

Press `?` outside a text field, or the question mark button of the top bar,
for this list inside the studio (Play's keys are in
[Playing a battle](playing.md#keyboard-shortcuts)).

| Keys | Does |
|---|---|
| ? | Opens the list of shortcuts; Esc closes it |
| Ctrl+K (Cmd+K on macOS) | Opens and closes the command palette: type to find an action or a definition by name or id, Up and Down to choose, Enter to run, Esc to close |
| Alt+W (Option+W on macOS) | Closes the active tab. Ignored while you are typing in a field |
| Delete | On a focused tab, closes it. Focus then moves to the next tab. On a focused definition of the library, deletes it (after a confirmation) |
| F2 | On a focused definition of the library, renames it |
| Shift+F10, Menu | On a focused definition or kind of the library, opens its menu |
| Ctrl+Z (Cmd+Z on macOS) | In an editor, undoes the last change, also while typing in a field |
| Ctrl+Shift+Z or Ctrl+Y (Cmd+Shift+Z on macOS) | In an editor, does an undone change again |
| Alt+Up, Alt+Down (Option on macOS) | On a focused entry of an editor, moves it up or down |
| Left, Right, Home, End | On a focused tab, move between tabs |
| Middle click | On a tab, closes it |
| Left, Right, Up, Down | On a focused divider, resize by 16 pixels |
| Enter, double click | On a divider, collapse or restore the area |
| Left, Right, Up, Down | On a focused accent square, choose the previous or next accent |

The board of a scenario ([Editing a scenario](scenario-editor.md)) has the keys
below. Ctrl+Z and Ctrl+Y work there as in every editor, which means that the
focus must be inside the editor (on the board, a field or a button of the tab):
after a click on the library or the empty page they do nothing.

| Keys | Does |
|---|---|
| Arrow keys | Move the cursor from cell to cell; the first one puts it on 0, 0 |
| 0 to 9 | Choose the elevation to paint, and the Elevation tool. Ignored while typing in a field |
| Enter, Space | On the cursor's cell: with the Select tool, pick up the unit there, or drop the one carried; with a painting tool, paint the cell. Held down while moving with the arrows, paint a stroke |
| Shift+Left, Right, Up, Down | Turn the selected unit that way |
| T | Switch the selected unit's team |
| Esc | Put down a unit that is picked up; otherwise go back to the Select tool. It also gives up the drag of a unit in progress. During a stroke it ends the stroke, which keeps the cells it has painted, and goes back to the Select tool |

Ctrl+W is not used: the browser keeps it.
