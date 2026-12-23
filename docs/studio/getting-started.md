# Getting started

## Requirements

- **Python 3.14 and [uv](https://docs.astral.sh/uv/)**: they run the server
  and the engine.
- **Node 22 or newer**, only to build the interface. Once `studio/dist/`
  exists, running the studio needs Python alone.

## Start the studio

From the repository root:

```sh
scripts/studio.sh
```

The script builds the interface when `studio/dist/` is missing or older than
the interface's sources (after a `git pull`, for instance), then starts the
server. The first run installs the npm packages, so it is slower than the next
ones. It takes the server's options (below), and
`scripts/studio.sh --check-build` only does the build step.

The same by hand:

```sh
npm --prefix studio ci
npm --prefix studio run build      # writes the interface to studio/dist/
uv run python -m src.studio        # starts the server
```

Repeat the build after the interface changes: `uv run python -m src.studio`
never rebuilds. If you start it before building, its root page tells you to
build first.

## The server and its options

The server listens on <http://127.0.0.1:8765> and opens the browser. Stop it
with Ctrl+C. Options:

| Option | Default | Meaning |
|---|---|---|
| `--host HOST` | `127.0.0.1` | Address to listen on. The studio has no login: keep it on the local machine |
| `--port PORT` | `8765` | Port |
| `--projects-dir DIR` | `~/llgambits-projects` | The folder that holds your projects; created when missing. `~` and relative paths are resolved |
| `--allow-host NAME` | none | Also answer to this host name; repeat it for more. See below |
| `--no-browser` | off | Do not open the browser |

The server answers only to requests addressed to `localhost`, `127.0.0.1`,
`::1` and the address given with `--host` (unless it is `0.0.0.0` or `::`,
which name no one address). Any other `Host` gets a 400 saying so. This stops
DNS rebinding: a page can point its own name at `127.0.0.1` and then talk to
the server, and read its answers, as if it were local, and the studio has no
login. To reach the studio by another name, such as a machine name on your
network, say so with `--allow-host`.

The check does not decide whether a page of another site can write blindly: a
form or a `no-cors` request to `localhost:8765` carries the right `Host`. Those
are stopped by the bodies of the writes, which the server reads only as
`application/json`; a page of another site cannot send that type without a
preflight request, and the server does not answer preflights.

The server runs one open project at a time. A second browser tab on the same
server shows the same project.

If the port is taken, the server says so in one line and exits; choose
another with `--port` ([Troubleshooting](troubleshooting.md#port-already-in-use)).

`scripts/studio-frontend.sh build` and `scripts/studio-backend.sh` are the two
halves of `scripts/studio.sh`, runnable from any folder.

## With Docker

The repository's `Dockerfile` builds the interface and the server into one
image, so a machine needs only Docker. Create the folder for the projects
first, or Docker creates it owned by root:

```sh
mkdir projects
docker build -t llgambits-studio .
docker run --rm -p 127.0.0.1:8765:8765 --user "$(id -u):$(id -g)" \
  -v "$PWD/projects:/projects" llgambits-studio
```

Then open <http://localhost:8765>. The studio has no login, so the
`127.0.0.1:` in `-p` keeps it on this computer. The projects folder of the
container is `/projects`, which the `-v` option ties to `projects/` on the
host; `--user` makes the files the studio writes there belong to you instead of
root. The image carries `examples/`, so the first start puts Sampler in that
folder too.

To open the studio to a network you trust, publish the port on every interface
of the host with `-p 8765:8765`, and pass `--allow-host NAME` after the image
name for the name the page is opened with. Troubleshooting has [the usual
Docker problems](troubleshooting.md#docker).

## Projects

A project is a folder with a `project.json` file and a `content/` folder
holding one subfolder per kind of content, each with one `.json` file per
definition:

```text
my-project/
  project.json
  presentation.json     (how things look; made when you first set a look)
  assets/               (the project's images; made with the first one)
  content/
    elements/  resources/  statuses/  passives/
    skills/    zones/      units/     scenarios/
```

The file name, without `.json`, is the definition's id. The format of the
files is documented with the engine ([contents](../engine/content.md)).

The first screen, the project picker, offers:

- **Recent projects** and **projects in the projects folder**: Open. The
  projects folder holds **Sampler**, the example project: at every
  start the studio copies `examples/sampler/` into the folder `sampler/` of the
  projects folder when that folder is missing. The copy is yours to change,
  and later starts leave it as it is; delete it to get a fresh one at the next
  start (after an update that changes the file formats, an old copy may no
  longer open: delete it the same way).
- **New project**: an empty project in the projects folder. The folder is
  named after the project (`My project` becomes `my-project`; a name with no
  ASCII letter or digit, such as `日本`, gives `project`, and a taken folder
  name gets `-2`, `-3`, ...). The project keeps its real name in `project.json`,
  which accepts only the keys `format`, `name`, `seed` (a whole number) and
  `team_colours` (the colours of the two teams on the board, which the
  [project settings](presentation.md#project-settings) change).
- **Copy the example**: copies `examples/sampler/` into the projects folder
  under the name you give, and opens the copy: a second, fresh copy next to
  Sampler. The example is a finished
  project with nine scenarios (five small ones, each showing one mechanic, and
  four reference battles with saved replays: [the examples](examples.md)); it is
  the quickest way to look around. Changing the copy never changes the
  original.
- **Open a folder**: any folder that is a project, wherever it is.

The projects folder is also where the studio keeps the list of recent
projects (`.studio.json`).

## Developing the interface

`npm --prefix studio run dev` (or `scripts/studio-frontend.sh`) serves the
interface with hot reload on <http://localhost:5173> and forwards `/api` to the
server at `http://127.0.0.1:8765` (`STUDIO_API` changes that); the proxy passes
on the `Host` of the page, so open the page as `localhost` or `127.0.0.1` (any
other name needs `--allow-host` on the server too); keep
`scripts/studio-backend.sh --no-browser` running beside it. The checks are
`npm --prefix studio run check`, `npm --prefix studio test` and
`npm --prefix studio run e2e` (which builds first and starts its own server
on a throwaway projects folder). The end-to-end tests drive Chromium, which is
downloaded once with `npx --prefix studio playwright install chromium`; run
that before the first `e2e`.
