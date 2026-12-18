"""Replays of the open project: reading them, checking them, playing them with changes.

A replay is a file `replays/<name>.json` written by the engine (see
`src.engine.replay`). It holds its own copy of the contents it was recorded on,
so it can be checked twice: against that copy (*own*: does the engine still play
it as recorded?) and against the project as it is now (*current*: do the
changes made since leave the battle as it was?). The studio only reads what the
engine's runs say; nothing here knows a rule.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import ValidationError

from src.engine.commands import IllegalCommand
from src.engine.content.errors import ContentErrors, field_path
from src.engine.defs.base import Team
from src.engine.defs.commands import Command
from src.engine.events import Event
from src.engine.replay import (
    SCENARIO,
    Recorder,
    Replay,
    catalog_of,
    check_replay,
    load_replay,
)
from src.studio.battles import MANUAL, BattleSession
from src.studio.errors import StudioError
from src.studio.project import REPLAYS_DIR, Project, ProjectState

ILLEGAL = "illegal: "
"""What the engine puts before the reason of a command it refuses, in the
`actual` of a divergence."""

CHANGES_ORIGIN = "Replay with changes"
"""The origin of a battle opened by replaying with changes."""


_MANUAL_TEAMS = {Team.PLAYER: MANUAL, Team.OPPONENT: MANUAL}
"""The controllers of a battle opened from a replay: the user gives every command."""


@dataclass(frozen=True)
class Check:
    """What playing a replay again says.

    Attributes:
        status: `same` if the battle goes as recorded, `diverges` if it differs
            somewhere, `error` if it cannot be played again.
        index: For `diverges`, the position among the commands of the first
            one that differs; None if the start of the battle differs.
        reason: For `diverges`, `events` if the command had other effects and
            `refused` if the rules now refuse it.
        message: For `refused`, the rules' reason; for `error`, the problem in
            words.
    """

    status: Literal["same", "diverges", "error"]
    index: int | None
    reason: Literal["events", "refused"] | None
    message: str | None


@dataclass(frozen=True)
class EventSlice:
    """The events one step of a battle added to its log.

    Attributes:
        first: Index in the log of the first event.
        events: The events, in order.
        names: The names of the units of the battle, by id.
    """

    first: int
    events: list[Event]
    names: dict[str, str]


@dataclass(frozen=True)
class ReplayChanges:
    """A replay played again on the current contents, where it differs.

    Attributes:
        index: Position of the first command that differs; None if the start
            of the battle differs or nothing does (see `old` and `new`).
        refused: Why the current contents refuse that command; None if they
            accept it or nothing differs.
        old: The events of that command, or of the start, on the contents of
            the replay; empty if nothing differs.
        new: The same on the current contents; empty if the command is refused
            or nothing differs.
        battle: A session on the current contents with the recorded commands
            up to the first one refused, its cursor at `index` (at the end if
            nothing differs).
    """

    index: int | None
    refused: str | None
    old: EventSlice
    new: EventSlice
    battle: BattleSession


def replay_path(project: Project, name: str) -> Path:
    """Gives the file of a replay, which may not exist."""
    return project.root / REPLAYS_DIR / f"{name}.json"


def problem_text(error: ContentErrors) -> str:
    """Tells the problems of some contents in a line: the first, and how many more."""
    text = str(error.errors[0])
    more = len(error.errors) - 1
    return f"{text} (and {more} more)" if more else text


def read_replay(path: Path) -> tuple[Replay | None, str | None]:
    """Reads a replay file without failing.

    Args:
        path: The file.

    Returns:
        The replay and None, or None and the problem in words.
    """
    try:
        return load_replay(path), None
    except OSError as error:
        return None, f"cannot be read: {error.strerror or error}"
    except UnicodeDecodeError:
        return None, "is not valid UTF-8 text"
    except ValidationError as error:
        first = error.errors()[0]
        place = field_path(first["loc"])
        return None, f"{place}: {first['msg']}" if place else first["msg"]


def get_replay(project: Project, name: str) -> Replay:
    """Reads the replay of a name.

    Raises:
        StudioError: If there is none (status 404), or the file does not read
            as a replay (status 422, the problem as the message).
    """
    relative = f"{REPLAYS_DIR}/{name}.json"
    path = replay_path(project, name)
    if not path.is_file():
        raise StudioError(f'No replay named "{name}"', status=404, path=relative)
    replay, problem = read_replay(path)
    if replay is None:
        raise StudioError(f"{relative} {problem}", status=422, path=relative)
    return replay


def scenario_of(replay: Replay) -> str | None:
    """Gives the id of the scenario of a replay; None if its content has none."""
    scenario = replay.content.get(SCENARIO)
    found = scenario.get("id") if isinstance(scenario, dict) else None
    return found if isinstance(found, str) else None


def scenario_name_of(replay: Replay) -> str | None:
    """Gives the name of the scenario of a replay; None if it has none."""
    scenario = replay.content.get(SCENARIO)
    found = scenario.get("name") if isinstance(scenario, dict) else None
    return found if isinstance(found, str) else None


def open_replay(name: str, replay: Replay) -> BattleSession:
    """Starts a session on the contents of a replay, with its commands as history.

    Args:
        name: The name of the replay, for the origin of the session.
        replay: The replay.

    Returns:
        A session of two manual teams on the contents the replay holds, its
        cursor at the start.

    Raises:
        StudioError: If the contents of the replay do not load (status 422,
            the problem as the message).
    """
    try:
        catalog = catalog_of(replay.content)
    except ContentErrors as error:
        raise StudioError(problem_text(error), status=422) from error
    scenario = scenario_of(replay)
    assert scenario is not None, "contents that load have a scenario with an id"
    return BattleSession(
        catalog,
        scenario,
        replay.seed,
        _MANUAL_TEAMS,
        [recorded.command for recorded in replay.commands],
        f"Replay {name}",
    )


def _checked(divergence_index: int | None, actual: str) -> Check:
    """Makes the check of a divergence from what the engine reported."""
    if actual.startswith(ILLEGAL):
        return Check("diverges", divergence_index, "refused", actual[len(ILLEGAL) :])
    return Check("diverges", divergence_index, "events", None)


def check_own(replay: Replay) -> Check:
    """Plays a replay again on the contents it holds.

    Args:
        replay: The replay.

    Returns:
        The check; `error` if the contents it holds do not load.
    """
    try:
        divergence = check_replay(replay)
    except ContentErrors as error:
        return Check("error", None, None, problem_text(error))
    if divergence is None:
        return Check("same", None, None, None)
    return _checked(divergence.index, divergence.actual)


def scenario_problem(replay: Replay, state: ProjectState) -> str | None:
    """Tells why a project cannot play the scenario of a replay.

    Args:
        replay: The replay.
        state: The state of the open project.

    Returns:
        The problem in words, None if the project can play the scenario.
    """
    scenario = scenario_of(replay)
    if scenario is None:
        return "The replay holds no scenario"
    entry = state.entry("scenarios", scenario)
    if entry is None:
        return f'The project has no scenario "{scenario}"'
    return entry.unplayable_reason


def check_current(replay: Replay, state: ProjectState) -> Check:
    """Plays a replay again on the contents of the project as they are now.

    Args:
        replay: The replay.
        state: The state of the open project.

    Returns:
        The check; `error` if the project cannot play the scenario.
    """
    problem = scenario_problem(replay, state)
    if problem is not None:
        return Check("error", None, None, problem)
    divergence = check_replay(replay, state.catalog)
    if divergence is None:
        return Check("same", None, None, None)
    return _checked(divergence.index, divergence.actual)


def _play(recorder: Recorder, commands: list[Command]) -> tuple[Recorder, list[int]]:
    """Carries out commands until the end or the first one the rules refuse.

    Returns:
        The recorder, and the length of the log after the start and after each
        command carried out.
    """
    marks = [len(recorder.state.log)]
    for command in commands:
        try:
            recorder.execute(command)
        except IllegalCommand:
            break
        marks.append(len(recorder.state.log))
    return recorder, marks


def _slice(recorder: Recorder, marks: list[int], index: int | None) -> EventSlice:
    """Takes the events of the start (`index` None) or of a command of a play."""
    step = 0 if index is None else index + 1
    state = recorder.state
    names = {unit.id: unit.name for unit in state.units.values()}
    if step >= len(marks):
        return EventSlice(len(state.log), [], names)
    first = 0 if step == 0 else marks[step - 1]
    return EventSlice(first, state.log[first : marks[step]], names)


def replay_changes(replay: Replay, state: ProjectState) -> ReplayChanges:
    """Plays a replay on the current contents and shows where it first differs.

    Args:
        replay: The replay.
        state: The state of the open project.

    Returns:
        Where it differs, the events of that point on both contents, and a
        session on the current contents to look at it.

    Raises:
        StudioError: If the project cannot play the scenario, or the contents
            of the replay do not load (status 422, the problem as the message).
    """
    problem = scenario_problem(replay, state)
    if problem is not None:
        raise StudioError(problem, status=422)
    try:
        own = catalog_of(replay.content)
    except ContentErrors as error:
        raise StudioError(problem_text(error), status=422) from error
    scenario = scenario_of(replay)
    assert scenario is not None, "a scenario that is in the project has an id"
    commands = [recorded.command for recorded in replay.commands]
    divergence = check_replay(replay, state.catalog)

    def session(history: list[Command]) -> BattleSession:
        return BattleSession(
            state.catalog,
            scenario,
            replay.seed,
            _MANUAL_TEAMS,
            history,
            CHANGES_ORIGIN,
        )

    if divergence is None:
        battle = session(commands)
        battle.goto(len(commands))
        empty = EventSlice(0, [], {})
        return ReplayChanges(None, None, empty, empty, battle)
    old = _play(Recorder(own, scenario, replay.seed), commands)
    new = _play(Recorder(state.catalog, scenario, replay.seed), commands)
    battle = session(new[0].commands)
    battle.goto(divergence.index or 0)
    refused = divergence.actual.removeprefix(ILLEGAL)
    return ReplayChanges(
        divergence.index,
        refused if divergence.actual.startswith(ILLEGAL) else None,
        _slice(*old, divergence.index),
        _slice(*new, divergence.index),
        battle,
    )
