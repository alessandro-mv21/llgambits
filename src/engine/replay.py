"""Replays: a battle recorded so that it can be saved, played again and checked.

A battle is determined by its contents, its seed and its commands, so a replay
holds exactly these, plus fingerprints to tell whether the engine still plays
the battle the way it was recorded:

- `content`: a copy of the scenario and of every definition it refers to
  (`referenced_content`), laid out as the files are (aliases such as `if` and
  `not`, defaults left out). A replay stays valid when the files change
  afterwards. The key `scenario` holds the scenario; every other kind of
  `KINDS` has a key with the list of the documents referred to, empty if none.
- `seed`: the seed of the dice.
- `start_fingerprint`: the fingerprint of the events of the log once the
  battle has started (battle begun, first turn).
- `commands`: the commands the battle accepted, in order, whoever gave them,
  each with the fingerprint of the events it produced. A refused command
  changes nothing and is not recorded. Commands are saved in full, defaulted
  fields included.
- `outcome`: how the battle ended; None for a battle still going on.

`check_replay` plays a replay again on a fresh battle, on its own contents or
on another catalog, and says where it first differs from the recording.

Example of the start of a saved replay:

    {"format": 2, "seed": 5, "content": {"scenario": {...}, "skills": [...]},
     "start_fingerprint": "9c1d0a4b7e2f",
     "commands": [{"command": {"type": "end_turn", "unit": "ramza",
                               "facing": null}, "fingerprint": "5d41402abc4b"}],
     "outcome": null}
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

from src.engine.battle import Battle, Simulation
from src.engine.catalog import KINDS, Catalog
from src.engine.commands import IllegalCommand
from src.engine.constants import FORMAT_VERSION
from src.engine.content.errors import ContentError, ContentErrors
from src.engine.content.loading import Document, build_catalog
from src.engine.content.refs import referenced_content
from src.engine.defs.base import Result
from src.engine.defs.commands import Command
from src.engine.events import fingerprint
from src.engine.state import BattleState

SCENARIO = "scenario"
"""Key of the scenario in the content of a replay."""


class ReplayCommand(BaseModel):
    """A command the battle accepted, and what it caused.

    Attributes:
        command: The command.
        fingerprint: Fingerprint of the events the command added to the log.
    """

    command: Command
    fingerprint: str


class ReplayOutcome(BaseModel):
    """How the recorded battle ended; the fields of `Outcome`.

    Attributes:
        result: Result, from the point of view of the player.
        reason: Why the battle ended.
        turns: Turns started in the battle.
        objectives: Ids of the objectives that held.
    """

    result: Result
    reason: str
    turns: int
    objectives: list[str]


class Replay(BaseModel):
    """A recorded battle. Not frozen: whoever holds it may change it.

    Attributes:
        format: Version of the file format.
        seed: Seed of the dice of the battle.
        content: The scenario under `scenario`, and under every other kind of
            `KINDS` the list of the documents of that kind the scenario refers
            to.
        start_fingerprint: Fingerprint of the events of the log once the
            battle has started.
        commands: The commands accepted, in order.
        outcome: How the battle ended, None if it had not ended.
    """

    format: Literal[2]
    seed: int
    content: dict[str, Any]
    start_fingerprint: str
    commands: list[ReplayCommand]
    outcome: ReplayOutcome | None


@dataclass(frozen=True)
class Divergence:
    """The first point where playing a replay again differs from the recording.

    Attributes:
        index: Position among the commands of the first one that differs, or
            None if the start of the battle differs.
        expected: The recorded fingerprint.
        actual: The fingerprint of the new play; for a command that the rules
            now refuse, `illegal: ` followed by the reason.
    """

    index: int | None
    expected: str
    actual: str


def _dump(content: object) -> Any:
    """Writes a definition the way a file holds it.

    Args:
        content: A definition.

    Returns:
        Its JSON data, with the aliases of the files and without the fields
        left at their defaults.
    """
    assert isinstance(content, BaseModel)
    return content.model_dump(mode="json", by_alias=True, exclude_defaults=True)


def content_of(catalog: Catalog, scenario_id: str) -> dict[str, Any]:
    """Copies the contents a scenario refers to, as a replay holds them.

    Args:
        catalog: Where the contents are defined.
        scenario_id: Id of the scenario.

    Returns:
        The scenario under `scenario` and the documents it refers to of every
        other kind, in the order of the catalog.
    """
    referenced = referenced_content(catalog, scenario_id)
    content: dict[str, Any] = {SCENARIO: _dump(catalog.scenarios[scenario_id])}
    for kind in KINDS:
        if kind != "scenarios":
            definitions = getattr(catalog, kind)
            content[kind] = [_dump(definitions[i]) for i in referenced[kind]]
    return content


def catalog_of(content: dict[str, Any]) -> Catalog:
    """Loads the contents of a replay into a catalog.

    The content of a replay comes from a file that anybody can edit, so nothing
    is taken for granted about its shape. A document is named in the errors by
    its kind and id, like a file (`skills/attack.json`), and by its place in
    the replay if it has no id (`content.skills[0]`).

    Args:
        content: The `content` of a replay.

    Returns:
        The catalog, whose only scenario is the one of the replay.

    Raises:
        ContentErrors: If a key is missing or does not hold a list (`scenario`
            holds one document), or if the documents are not valid.
    """
    documents: list[Document] = []
    errors: list[ContentError] = []
    for kind in KINDS:
        key = SCENARIO if kind == "scenarios" else kind
        if key not in content:
            errors.append(ContentError("content", key, "missing"))
            continue
        held = content[key]
        if key != SCENARIO and not isinstance(held, list):
            errors.append(ContentError("content", key, "expected a list"))
            continue
        for i, data in enumerate([held] if key == SCENARIO else held):
            content_id = data.get("id") if isinstance(data, dict) else None
            if isinstance(content_id, str):
                path = f"{kind}/{content_id}.json"
            else:
                path = f"content.{key}" + ("" if key == SCENARIO else f"[{i}]")
            documents.append(Document(kind, path, data))
    if errors:
        raise ContentErrors(tuple(errors))
    return build_catalog(documents)


class Recorder:
    """A battle that writes down the commands it accepts.

    It carries out commands as a `Battle` does, so it can be played by anything
    that plays a battle (`play_out`).

    Attributes:
        state: Everything that changes in the battle.
    """

    def __init__(self, catalog: Catalog, scenario_id: str, seed: int) -> None:
        """Creates the battle and starts it.

        Args:
            catalog: Definitions the battle uses.
            scenario_id: Id of the scenario in the catalog.
            seed: Seed of the dice.
        """
        self._catalog = catalog
        self._scenario_id = scenario_id
        self._seed = seed
        self._battle = Battle.create(catalog, scenario_id, seed)
        self._battle.start()
        self._start = fingerprint(self._battle.state.log)
        self._commands: list[ReplayCommand] = []

    @property
    def state(self) -> BattleState:
        """The state of the battle."""
        return self._battle.state

    def execute(self, command: Command) -> None:
        """Carries out a command and records it.

        Args:
            command: The command of the unit in turn.

        Raises:
            IllegalCommand: If the rules refuse it; nothing is recorded.
        """
        known = len(self.state.log)
        self._battle.execute(command)
        self._commands.append(
            ReplayCommand(
                command=command, fingerprint=fingerprint(self.state.log[known:])
            )
        )

    def simulate(self, command: Command) -> Simulation:
        """Plays a command on a copy of the battle, to see what it would do.

        Nothing is recorded and the battle is left as it was; see
        `Battle.simulate`.

        Args:
            command: The command to simulate.

        Returns:
            The copy after the command and the events it added to its log.

        Raises:
            IllegalCommand: If `execute` would refuse the command.
        """
        return self._battle.simulate(command)

    @property
    def commands(self) -> list[Command]:
        """The commands accepted so far, in order, as a new list."""
        return [recorded.command for recorded in self._commands]

    def replay(self) -> Replay:
        """Takes the replay of the battle so far.

        Returns:
            A replay that is a snapshot: commands executed afterwards are not
            in it.
        """
        outcome = self.state.outcome
        return Replay(
            format=FORMAT_VERSION,
            seed=self._seed,
            content=content_of(self._catalog, self._scenario_id),
            start_fingerprint=self._start,
            commands=list(self._commands),
            outcome=None
            if outcome is None
            else ReplayOutcome(
                result=outcome.result,
                reason=outcome.reason,
                turns=outcome.turns,
                objectives=list(outcome.objectives),
            ),
        )


def replay_scenario(replay: Replay) -> str:
    """Names the scenario a replay was recorded on.

    Args:
        replay: The replay.

    Returns:
        The id of the scenario held in its content.

    Raises:
        KeyError: If the content has no scenario with an id (a replay edited by
            hand).
    """
    return replay.content[SCENARIO]["id"]


def check_replay(replay: Replay, catalog: Catalog | None = None) -> Divergence | None:
    """Plays a replay again and compares it with the recording.

    The battle is built from the scenario of the replay, started with its seed,
    and the commands are carried out in order, each followed by the comparison
    of the fingerprint of the events it produced. By default the definitions
    are the ones the replay holds; given a catalog, they are the catalog's, so
    a difference tells that the replay no longer plays the same there.

    Args:
        replay: The replay to play again.
        catalog: Where to play it, or None for the contents of the replay.

    Returns:
        The first difference, or None if the battle goes as recorded. A command
        that the rules now refuse is a difference at its index.

    Raises:
        ContentErrors: If no catalog is given and the contents of the replay are
            not valid: a kind missing or not held as a list, or a document that
            loading refuses.
        KeyError: If a catalog is given and has no scenario with the id of the
            one of the replay (`unknown scenario: <id>`).
    """
    if catalog is None:
        catalog = catalog_of(replay.content)
    scenario_id = replay_scenario(replay)
    if scenario_id not in catalog.scenarios:
        raise KeyError(f"unknown scenario: {scenario_id}")
    battle = Battle.create(catalog, scenario_id, replay.seed)
    battle.start()
    actual = fingerprint(battle.state.log)
    if actual != replay.start_fingerprint:
        return Divergence(None, replay.start_fingerprint, actual)
    for index, recorded in enumerate(replay.commands):
        known = len(battle.state.log)
        try:
            battle.execute(recorded.command)
        except IllegalCommand as refused:
            return Divergence(index, recorded.fingerprint, f"illegal: {refused}")
        actual = fingerprint(battle.state.log[known:])
        if actual != recorded.fingerprint:
            return Divergence(index, recorded.fingerprint, actual)
    return None


def save_replay(replay: Replay, path: Path) -> None:
    """Writes a replay as a JSON file.

    Commands are written with every field, those left at their defaults too.

    Args:
        replay: The replay.
        path: The file to write.
    """
    text = replay.model_dump_json(indent=2)
    path.write_text(text + "\n", encoding="utf-8")


def load_replay(path: Path) -> Replay:
    """Reads a replay from a JSON file.

    Args:
        path: The file to read.

    Returns:
        The replay.

    Raises:
        ValidationError: If the file is not a replay of the current format.
    """
    return Replay.model_validate_json(path.read_text(encoding="utf-8"))
