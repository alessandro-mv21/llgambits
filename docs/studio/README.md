# The studio

The studio is a web interface for the combat engine: a game design tool to
browse, inspect and edit the content of a project and (in the next versions)
to run battles. It is a local program: a Python server (`src/studio/`) that
serves a JSON API and the built interface (`studio/`), used from the browser.
Nothing leaves your computer.

This guide describes what exists today: projects, the library, the editors for
every kind of content with autosave and undo, creating, renaming and deleting
definitions, uses and problems. Running battles and the LLM come in later
plans.

| Page | Content |
|---|---|
| [Getting started](getting-started.md) | Requirements, building the interface, running the server and its options, the projects folder, the example project |
| [The workspace](workspace.md) | The areas of the window, the library, the definition view, Properties, Problems, how changes on disk are picked up, theme and accent, the keyboard shortcuts |
| [Editing content](editors.md) | The editor (header, entries as sentences, Properties form and JSON view), the widgets, saving and undo, conflicts with changes on disk, new, copy, rename, delete and the trash |

For the engine behind it, see the [code map](../engine/code-map.md).
