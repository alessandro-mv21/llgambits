"""Command line of the engine: play, replay, describe content, export schemas.

    uv run python -m src.engine.cli play SCENARIO [--seed N] [--content DIR ...]
                                                  [--record FILE]
    uv run python -m src.engine.cli replay FILE
    uv run python -m src.engine.cli describe KIND ID
    uv run python -m src.engine.cli schema [KIND] [--out DIR]

`play` plays the scenario with the minimal controller for every unit and tells
the battle one line per event (`describe`), without the events that only the
log keeps, then `Result: <result> (<reason>) after <turns> turns`.

`replay` plays a recorded battle again and prints `Replay OK: <n> commands`, or
where it first differs, `Diverges at command <i>: expected <fingerprint>, got
<fingerprint>` (`at start` instead of `command <i>` if the events of the start
differ). For a command that the rules now refuse, `got` is followed by
`illegal: <reason>` instead of a fingerprint.

`describe` prints what a content of the default roots does, in English: its summary
(`summarize`), then one line `<path>: <sentence>` for each entry of its lists
(`effects[0]`, `reactions[1]`...), as `describe_entries` writes them. A scenario
names its units by their names.

`schema` prints the JSON Schema of one kind of file (the kinds of content,
`commands`, `replays`), or of all of them as one object if no kind is given.
With `--out DIR` it writes `<kind>.schema.json` in `DIR` instead, for the kind
given or for all, and prints a line `Wrote <file>` for each.

Exit codes: 0 if all went well; 1 if a replay diverges; 2 if the input is not
valid: a `--content` directory that does not exist, contents that fail to load
(one error per line on standard error), a scenario or a content that does not
exist, a replay
file that cannot be read or is not a replay, a file to record to or a directory
of schemas that cannot be written. Wrong arguments are refused by `argparse`,
which exits with 2 as well.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from pydantic import ValidationError

from src.engine.catalog import KINDS, Catalog
from src.engine.content.errors import (
    ContentError,
    ContentErrors,
    validation_problems,
)
from src.engine.content.loading import DEFAULT_ROOTS, load_catalog
from src.engine.content.schema import SCHEMA_KINDS, all_schemas, schema_for
from src.engine.content.sentences import (
    catalog_namer,
    describe_entries,
    summarize,
    with_units,
)
from src.engine.controller import play_out
from src.engine.describe import describe
from src.engine.events import LOG_ONLY
from src.engine.replay import Recorder, check_replay, load_replay, save_replay

DEFAULT_SEED = 1
"""Seed of the dice when `play` is not given one."""


def _fail(errors: Sequence[object]) -> int:
    """Writes one error for each line on standard error.

    Returns:
        The exit code for invalid input, 2.
    """
    for error in errors:
        print(error, file=sys.stderr)
    return 2


def _play(args: argparse.Namespace) -> int:
    """Plays a scenario and tells it. See the module docstring."""
    missing = [folder for folder in args.content or [] if not folder.is_dir()]
    if missing:
        return _fail([f"{folder}: the directory does not exist" for folder in missing])
    try:
        catalog: Catalog = load_catalog(args.content or DEFAULT_ROOTS)
    except ContentErrors as errors:
        return _fail(errors.errors)
    if args.scenario not in catalog.scenarios:
        have = ", ".join(catalog.scenarios)
        return _fail([f'Unknown scenario "{args.scenario}"; the contents have: {have}'])
    recorder = Recorder(catalog, args.scenario, args.seed)
    outcome = play_out(recorder)
    state = recorder.state
    names = {unit.id: unit.name for unit in state.units.values()}
    for event in state.log:
        if event.kind not in LOG_ONLY:
            print(describe(event, names))
    print(f"Result: {outcome.result} ({outcome.reason}) after {outcome.turns} turns")
    if args.record is not None:
        try:
            save_replay(recorder.replay(), args.record)
        except OSError as error:
            return _fail([f"{args.record}: {error.strerror}"])
    return 0


def _replay(args: argparse.Namespace) -> int:
    """Plays a recorded battle again and compares it. See the module docstring."""
    path: Path = args.file
    try:
        replay = load_replay(path)
    except ValidationError as error:
        return _fail(
            [
                ContentError(str(path), field, reason)
                for field, reason in validation_problems(error)
            ]
        )
    except (OSError, ValueError) as error:
        return _fail([f"{path}: {error}"])
    try:
        divergence = check_replay(replay)
    except ContentErrors as errors:
        return _fail(errors.errors)
    if divergence is None:
        print(f"Replay OK: {len(replay.commands)} commands")
        return 0
    where = "start" if divergence.index is None else f"command {divergence.index}"
    print(
        f"Diverges at {where}: expected {divergence.expected}, got {divergence.actual}"
    )
    return 1


def _describe(args: argparse.Namespace) -> int:
    """Tells what a content does. See the module docstring."""
    try:
        catalog: Catalog = load_catalog(DEFAULT_ROOTS)
    except ContentErrors as errors:
        return _fail(errors.errors)
    contents = getattr(catalog, args.kind)
    if args.id not in contents:
        have = ", ".join(contents) or "none"
        return _fail(
            [f'Unknown content "{args.kind}/{args.id}"; {args.kind} has: {have}']
        )
    definition = contents[args.id]
    name = catalog_namer(catalog)
    if args.kind == "scenarios":
        name = with_units(name, definition)
    print(summarize(definition, name))
    data = json.loads(Path(catalog.paths[(args.kind, args.id)]).read_text("utf-8"))
    for path, sentence in describe_entries(args.kind, data, name).items():
        print(f"{path}: {sentence}")
    return 0


def _schema(args: argparse.Namespace) -> int:
    """Prints or writes JSON Schemas. See the module docstring."""
    schemas = all_schemas() if args.kind is None else {args.kind: schema_for(args.kind)}
    if args.out is None:
        shown = schemas if args.kind is None else schemas[args.kind]
        print(json.dumps(shown, indent=2))
        return 0
    try:
        args.out.mkdir(parents=True, exist_ok=True)
        for kind, schema in schemas.items():
            file = args.out / f"{kind}.schema.json"
            file.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
            print(f"Wrote {file}")
    except OSError as error:
        return _fail([f"{args.out}: {error.strerror}"])
    return 0


def _parser() -> argparse.ArgumentParser:
    """Builds the parser of the commands."""
    parser = argparse.ArgumentParser(prog="python -m src.engine.cli")
    commands = parser.add_subparsers(dest="command", required=True)

    play = commands.add_parser("play", help="play a scenario and tell the battle")
    play.add_argument("scenario", help="id of the scenario")
    play.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help=f"seed of the dice (default {DEFAULT_SEED})",
    )
    play.add_argument(
        "--content",
        type=Path,
        action="append",
        metavar="DIR",
        help="folder of contents; repeat it for more (default: the content of examples/sampler)",
    )
    play.add_argument(
        "--record", type=Path, metavar="FILE", help="save the battle as a replay"
    )
    play.set_defaults(run=_play)

    replay = commands.add_parser("replay", help="play a recorded battle again")
    replay.add_argument("file", type=Path, help="the replay file")
    replay.set_defaults(run=_replay)

    describe = commands.add_parser(
        "describe", help="tell what a content does, in English"
    )
    describe.add_argument("kind", choices=KINDS, help="kind of content")
    describe.add_argument("id", help="id of the content")
    describe.set_defaults(run=_describe)

    schema = commands.add_parser("schema", help="print or write JSON Schemas")
    schema.add_argument(
        "kind", nargs="?", choices=SCHEMA_KINDS, help="one schema (default: all)"
    )
    schema.add_argument(
        "--out", type=Path, metavar="DIR", help="write <kind>.schema.json files here"
    )
    schema.set_defaults(run=_schema)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Runs a command of the line.

    Args:
        argv: The arguments after the program name; `sys.argv[1:]` if None.

    Returns:
        The exit code, as the module docstring describes. Arguments that
        `argparse` refuses end the program with `SystemExit(2)` instead.
    """
    args = _parser().parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
