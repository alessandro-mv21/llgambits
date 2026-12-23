# The studio

The studio is a web interface for the combat engine: a game design tool to
browse, inspect and edit the content of a project, play its battles and count
their results. It is a local program: a Python server (`src/studio/`) that
serves a JSON API and the built interface (`studio/`), used from the browser.
Nothing leaves your computer.

Start with [Getting started](getting-started.md) (`scripts/studio.sh`, or
Docker), and **Copy the example** for a finished project to look around in.
This guide describes what exists today: projects, the library, the editors for
every kind of content with autosave and undo, creating, renaming and deleting
definitions, uses and problems, the board of a scenario with the values each
unit inherits, how things look, and playing a battle (by hand, with
controllers, with time travel and a log that explains every event), saving
battles as replays and checking them, and playing a scenario many times to count
the results. The LLM comes in a later plan: nothing in the studio writes
gambits or calls a model yet.

| Page | Content |
|---|---|
| [Getting started](getting-started.md) | Requirements, the start script and building the interface, the server and its options, Docker, the projects folder, the example project |
| [The workspace](workspace.md) | The areas of the window, the library, the definition view, Properties, Problems, how changes on disk are picked up, theme and accent |
| [Editing content](editors.md) | The editor (header, entries as sentences, Properties form and JSON view), the widgets, saving and undo, conflicts with changes on disk, new, copy, rename, delete and the trash |
| [Editing a scenario](scenario-editor.md) | The board and its tools, placing and turning units, where each value of a unit comes from, battles without a grid, the direction |
| [Playing a battle](playing.md) | Setting up a battle, the Play screen, commands and the preview, the animation, the log, controllers, step and run, time travel, dialogue, how to register a controller |
| [Replays](replays.md) | What a replay is, saving a battle, the Replays tab, the two checks (own content and current content) and what each tells, replay with changes, opening and deleting, using replays as regression tests |
| [Batch simulation](batch.md) | Running a scenario for many seeds, the settings, what every statistic counts, exporting, opening a battle, the caveat about controllers |
| [Presentation](presentation.md) | Tokens, team rings, zones, badges, images and icons, the Presentation tab, defaults, the project settings, the icon credits |
| [Keyboard shortcuts](shortcuts.md) | Every key of the studio, by group: everywhere, playing, boards, editing, library, tabs, panels, the command palette |
| [The example project](examples.md) | The nine scenarios of `examples/sampler/`, the mechanic each exercises, how to open their replays, and what the four reference battles leave out |
| [Troubleshooting](troubleshooting.md) | The interface not built or old, a port in use, another project open, a broken file, a battle lost after a restart, Docker |

For the engine behind it, see the [code map](../engine/code-map.md).
