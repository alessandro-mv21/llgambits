# Troubleshooting

Each entry says what you see, why, and what to do.

## The page says the interface is not built

- **You see**: a page with "The studio's interface is not built", at
  `http://127.0.0.1:8765`.
- **Why**: `studio/dist/` does not exist: the server runs, but the interface
  has not been built.
- **Do**: stop the server and start it with `scripts/studio.sh`, which builds
  first; or build by hand with `npm --prefix studio ci && npm --prefix studio
  run build`. Building needs Node 22 or newer.

## The interface is old

- **You see**: a button or a field the guide describes is missing, or an action
  fails with an error the guide does not know.
- **Why**: the interface in `studio/dist/` was built from older sources than the
  server running now, for instance after a `git pull`. `uv run python -m
  src.studio` serves what is there and never rebuilds.
- **Do**: start with `scripts/studio.sh`, which rebuilds when the sources are
  newer than the build; or build by hand, then reload the page.

## Port already in use

- **You see**: "Port 8765 is already in use: stop the program that holds it or
  choose another port with --port." and the server exits.
- **Why**: another program, often a studio you started earlier, listens on the
  port.
- **Do**: stop that program (Ctrl+C in its terminal), or start this one on
  another port: `scripts/studio.sh --port 8766`.

## "Another project is open"

- **You see**: an error that reads "Another project is open: <name>" when you
  save or change something, and the studio starting over with that project.
- **Why**: the server holds one open project at a time, and another browser tab
  (or another window of the studio) opened a different one. Your tab was
  still showing the first.
- **Do**: nothing is lost on disk; the studio reloads on the project the server
  has now. To go back to the first one, open it from the project picker. Use
  one tab per server.

## A file of the project is broken

- **You see**: a red number on a definition of the library, rows in the
  **Problems** panel, a scenario marked **Unplayable** with its reason, or an
  editor tab that shows the file's text instead of a form.
- **Why**: a file does not read: not JSON, not an object, a field of the wrong
  kind, or an id that points at nothing. The studio loads what it can and keeps
  the rest, with its problems, instead of refusing the project.
- **Do**: click the row of **Problems** to open the definition at its field and
  fix it, or edit the file with any other program: the studio picks up the
  change within about two seconds and loads it again
  ([Changes on disk](workspace.md#changes-on-disk)). A file that is not a JSON
  object (for instance cut short by another program) shows its text as it is.
  A broken replay is listed in the Replays tab with its problem and can be
  deleted ([Replays](replays.md#the-replays-tab)).

## A battle, replay or batch is gone after a restart

- **You see**: the project picker, with a "Reopen" button for the project you
  had; or, in Play, "This battle is no longer on the server (it restarts
  empty)" with **Back to Design** and **Start again**; or, in the Batch tab,
  "This batch is no longer on the server."
- **Why**: battles, the battle of a replay and batches live in the server's
  memory, not in the project. A restart, or another tab that reopened the
  project, forgets them. After a restart the open project is forgotten too, so
  the page goes back to the picker first.
- **Do**: **Reopen** the project (the studio never does it by itself), then
  **Start again**: it plays the same scenario with the same seed and
  controllers. A battle you want to keep belongs in a replay: **Save replay**
  writes it to the project ([Replays](replays.md)). A batch is run again from
  its form.

## The interface says "Something went wrong"

- **You see**: a message that starts with "Something went wrong", with a
  **Details** toggle.
- **Why**: an error the studio did not expect. The interface never shows a
  traceback; the details hold what the server said.
- **Do**: open **Details**, and if the cause is not clear, reload the page: the
  project is on disk and the studio reads it again. The server's terminal has
  the rest.

## Docker

The commands are in [Getting started](getting-started.md#with-docker).

### The files of the projects folder belong to root

- **You see**: files that you cannot edit in `projects/` on the host, or an
  error that a file cannot be written.
- **Why**: without `--user`, the container runs as root and creates files as
  root; and if the host folder did not exist when `docker run` started, Docker
  created it owned by root.
- **Do**: create the folder yourself before the first run, and start with
  `--user "$(id -u):$(id -g)"`. To take back files already written as root:
  `sudo chown -R "$(id -u):$(id -g)" projects`.

### "This server does not answer to <name>", or nothing answers from another computer

- **You see**: the page or a request answered with status 400 and "This server
  does not answer to `<name>`"; or, from another computer, nothing answers at
  the host's address.
- **Why**: the studio answers only to `localhost`, `127.0.0.1`, `::1` and the
  address it listens on, to stop other sites from reaching it
  ([Getting started](getting-started.md#the-server-and-its-options)). In a
  container the address is `0.0.0.0`, which names no one address, so any other
  name you open the page with is refused, such as a machine name on your
  network. And the `-p 127.0.0.1:8765:8765` of the guide publishes the port on
  this computer only; `-p 8765:8765` publishes it on every interface, and the
  host's firewall may still block it.
- **Do**: on the same computer, open it as `http://localhost:8765`. From
  another one, the studio has no login, so open it to a network only where you
  trust everyone on it: publish with `-p 8765:8765` and pass the name you use
  after the image name: `docker run ... llgambits-studio --allow-host
  my-machine`.
