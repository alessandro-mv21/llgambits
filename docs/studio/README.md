# The studio

The studio is a web interface for the combat engine: a game design tool to
browse, inspect and (in the next versions) edit the content of a project, and
to run battles. It is a local program: a Python server (`src/studio/`) that
serves a JSON API and the built interface (`studio/`), used from the browser.
Nothing leaves your computer.

This guide describes what exists today, the first plan of the studio:
projects, the library, a read-only view of each definition, uses, and
problems. Editing, running battles and the LLM come in later plans.

| Page | Content |
|---|---|
| [Getting started](getting-started.md) | Requirements, building the interface, running the server and its options, the projects folder, the example project |
| [The workspace](workspace.md) | The areas of the window, the library, the definition view, Properties, Problems, how changes on disk are picked up, the keyboard shortcuts |

For the engine behind it, see the [code map](../engine/code-map.md).
