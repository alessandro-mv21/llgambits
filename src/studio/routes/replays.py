"""Routes of the replays of the open project and of replaying with changes.

Every route takes `project`, the folder of the project the client has open, as a
query parameter, and is refused (409) when the server has another one open. The
files are `replays/<name>.json`, written by the engine; the studio reads what
the engine's runs say (checks, divergences, events) and decides nothing.
"""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel

from src.engine.replay import Replay, ReplayOutcome
from src.studio.battles import BattleSessions
from src.studio.project import REPLAYS_DIR, Project
from src.studio.replays import (
    Check,
    EventSlice,
    ReplayChanges,
    check_current,
    check_own,
    get_replay,
    open_replay,
    read_replay,
    replay_changes,
    scenario_name_of,
    scenario_of,
)
from src.studio.routes.battles import (
    BattleView,
    EventView,
    Sessions,
    battle_view,
    event_views,
)
from src.studio.routes.deps import CurrentProject
from src.studio.writes import check_id, require_open, save_replay_file, trash_file

router = APIRouter(tags=["replays"])


def checked_project(
    project: CurrentProject, requested: Annotated[str, Query(alias="project")]
) -> Project:
    """Gives the open project once the client has said it is the one it has open."""
    require_open(project, requested, "replays")
    return project


OpenProject = Annotated[Project, Depends(checked_project)]
"""The open project, for a request that says it is the one the client has open."""


class ReplayInfo(BaseModel):
    """A replay file of the project.

    Attributes:
        name: Name of the replay, the file's name without `.json`.
        scenario: Id of the scenario it was recorded on; None if the file does
            not read as a replay or holds none.
        scenario_name: Name of that scenario; None if it has none.
        seed: Seed of the dice; None if the file does not read as a replay.
        commands: Number of commands recorded; None if the file does not read
            as a replay.
        outcome: How the recorded battle ended; None if it had not ended or the
            file does not read as a replay.
        problem: Why the file does not read as a replay, in words; None when
            it does.
    """

    name: str
    scenario: str | None
    scenario_name: str | None
    seed: int | None
    commands: int | None
    outcome: ReplayOutcome | None
    problem: str | None


class SaveReplay(BaseModel):
    """Body of the route that saves a battle as a replay.

    Attributes:
        battle: Id of the battle session to save, up to its cursor.
    """

    battle: str


class NamedChecks(BaseModel):
    """The two checks of a replay.

    Attributes:
        own: Playing it again on the contents it holds.
        current: Playing it again on the contents of the project now.
    """

    own: Check
    current: Check


class ReplayChecks(NamedChecks):
    """The two checks of a named replay.

    Attributes:
        name: Name of the replay.
    """

    name: str


class Changes(BaseModel):
    """Where a battle first differs on the current contents.

    Attributes:
        index: Position of the first command that differs; None for the start
            of the battle, or when nothing differs.
        refused: Why the current contents refuse that command; None if they
            accept it or nothing differs.
        old_events: The events of that command, or of the start, on the
            contents the battle was recorded on; empty if nothing differs.
        new_events: The same on the current contents; empty if the command is
            refused or nothing differs.
        battle: A new battle on the current contents holding the recorded
            commands up to the first one refused, its cursor at `index` (0 for
            the start; at the end if nothing differs).
    """

    index: int | None
    refused: str | None
    old_events: list[EventView]
    new_events: list[EventView]
    battle: BattleView


def _info(name: str, replay: Replay | None, problem: str | None) -> ReplayInfo:
    if replay is None:
        return ReplayInfo(
            name=name,
            scenario=None,
            scenario_name=None,
            seed=None,
            commands=None,
            outcome=None,
            problem=problem,
        )
    return ReplayInfo(
        name=name,
        scenario=scenario_of(replay),
        scenario_name=scenario_name_of(replay),
        seed=replay.seed,
        commands=len(replay.commands),
        outcome=replay.outcome,
        problem=None,
    )


def _views(events: EventSlice) -> list[EventView]:
    return event_views(events.first, events.events, events.names)


def _changes(
    changes: ReplayChanges, project: Project, sessions: BattleSessions
) -> Changes:
    sessions.add(changes.battle)
    return Changes(
        index=changes.index,
        refused=changes.refused,
        old_events=_views(changes.old),
        new_events=_views(changes.new),
        battle=battle_view(changes.battle, project.state()),
    )


def _read_all(project: Project) -> list[tuple[str, Replay | None, str | None]]:
    """Reads every replay file, by name, as `(name, replay, problem)`."""
    folder = project.root / REPLAYS_DIR
    paths: list[Path] = sorted(folder.glob("*.json")) if folder.is_dir() else []
    return [(path.stem, *read_replay(path)) for path in paths if path.is_file()]


@router.get("/replays")
def list_replays(project: OpenProject) -> list[ReplayInfo]:
    """Lists the replays of the project, by name.

    A file that does not read as a replay is listed too, with its problem and
    nothing else.
    """
    return [_info(*found) for found in _read_all(project)]


@router.put("/replays/{name}")
def save_replay(
    name: str,
    body: SaveReplay,
    project: OpenProject,
    sessions: Sessions,
    replace: bool = False,
) -> ReplayInfo:
    """Saves a battle up to its cursor as the replay of a name.

    A name that is not an id (`[a-z0-9_]+`) is refused (422), and so is a name
    that exists (409) unless `replace` is true.
    """
    check_id(name, "name", status=422)
    session = sessions.get(body.battle)
    with session.lock:
        replay = session.replay()
    save_replay_file(project, name, replay, replace)
    return _info(name, replay, None)


@router.delete("/replays/{name}", status_code=204)
def delete_replay(name: str, project: OpenProject) -> Response:
    """Moves a replay to `.trash/replays/`, named as a deleted content is."""
    trash_file(project, f"{REPLAYS_DIR}/{name}.json", REPLAYS_DIR, name)
    return Response(status_code=204)


@router.post("/replays/{name}/open")
def open_saved_replay(
    name: str, project: OpenProject, sessions: Sessions
) -> BattleView:
    """Starts a battle on the contents of a replay, to look at it step by step.

    Both teams are manual, the recorded commands are the history and the
    cursor is at the start.
    """
    session = open_replay(f"Replay {name}", get_replay(project, name))
    sessions.add(session)
    return battle_view(session, project.state())


@router.post("/replays/check")
def check_all(project: OpenProject) -> list[ReplayChecks]:
    """Checks every replay of the project, both ways, by name."""
    state = project.state()
    checks = []
    for name, replay, problem in _read_all(project):
        if replay is None:
            broken = Check("error", None, None, f"{name}.json {problem}")
            checks.append(ReplayChecks(name=name, own=broken, current=broken))
        else:
            checks.append(
                ReplayChecks(
                    name=name,
                    own=check_own(replay),
                    current=check_current(replay, state),
                )
            )
    return checks


@router.post("/replays/{name}/check")
def check_saved_replay(name: str, project: OpenProject) -> NamedChecks:
    """Plays a replay again on its own contents and on those of the project."""
    replay = get_replay(project, name)
    return NamedChecks(
        own=check_own(replay), current=check_current(replay, project.state())
    )


@router.post("/replays/{name}/changes")
def saved_replay_changes(
    name: str, project: OpenProject, sessions: Sessions
) -> Changes:
    """Shows where a replay first differs on the contents of the project.

    A project that cannot play the replay's scenario is refused (422) with the
    problem.
    """
    replay = get_replay(project, name)
    return _changes(replay_changes(replay, project.state()), project, sessions)


@router.post("/battles/{battle_id}/changes")
def battle_changes(battle_id: str, project: OpenProject, sessions: Sessions) -> Changes:
    """Shows where a battle, up to its cursor, first differs on the project's contents."""
    session = sessions.get(battle_id)
    with session.lock:
        replay = session.replay()
    return _changes(replay_changes(replay, project.state()), project, sessions)
