"""Routes of batches: a scenario played for many seeds in worker processes.

Every route takes `project`, the folder of the project the client has open, as a
query parameter, and is refused (409) when the server has another one open. The
figures come from the engine's battles (see `src.studio.batch`); these routes
only start, follow, stop and read them.
"""

import json
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.responses import Response

from src.engine.controller import CONTROLLERS
from src.engine.defs.base import Result, Team
from src.engine.replay import Recorder, Replay, content_of
from src.studio.batch import Batch, Batches, Summary, summarise
from src.studio.errors import StudioError
from src.studio.project import Project
from src.studio.replays import open_replay
from src.studio.routes.battles import (
    BattleView,
    Controllers,
    Sessions,
    battle_view,
)
from src.studio.routes.content import find_entry
from src.studio.routes.deps import CurrentProject, workspace
from src.studio.writes import require_open

router = APIRouter(tags=["batches"])


def checked_project(
    project: CurrentProject, requested: Annotated[str, Query(alias="project")]
) -> Project:
    """Gives the open project once the client has said it is the one it has open."""
    require_open(project, requested, "batches")
    return project


OpenProject = Annotated[Project, Depends(checked_project)]
"""The open project, for a request that says it is the one the client has open."""

MAX_BATTLES = 1000
"""Most battles one batch plays."""


class Seeds(BaseModel):
    """The seeds of a batch.

    Attributes:
        first: The first seed.
        count: How many battles, one for each of the seeds `first` to
            `first + count - 1`.
    """

    first: int
    count: Annotated[int, Field(ge=1, le=MAX_BATTLES)]


class NewBatch(BaseModel):
    """Body of the route that starts a batch.

    Attributes:
        scenario: Id of the scenario to play.
        seeds: The seeds to play it with.
        controllers: Who plays each team: a registered controller, not manual.
    """

    scenario: str
    seeds: Seeds
    controllers: Controllers


class BatchStarted(BaseModel):
    """Answer of the route that starts a batch.

    Attributes:
        id: Identifier of the batch.
    """

    id: str


class BattleRow(BaseModel):
    """How one battle of a batch ended.

    Attributes:
        seed: Seed of the battle.
        result: Result, from the point of view of the player.
        reason: Why the battle ended.
        turns: Turns started in the battle.
    """

    seed: int
    result: Result
    reason: str
    turns: int


class BatchView(BaseModel):
    """A batch and what has finished of it.

    Attributes:
        id: Identifier of the batch.
        scenario: Id of the scenario.
        seeds: The seeds it plays.
        controllers: Who plays each team.
        done: Battles finished and kept.
        total: Battles the batch was asked to play.
        running: Whether it is still playing battles.
        cancelled: Whether it stopped before playing them all, asked to or
            because a battle failed.
        error: Why a battle failed and the batch stopped; None otherwise.
        summary: The statistics of the finished battles.
        battles: The finished battles, in seed order.
    """

    id: str
    scenario: str
    seeds: Seeds
    controllers: Controllers
    done: int
    total: int
    running: bool
    cancelled: bool
    error: str | None
    summary: Summary
    battles: list[BattleRow]


def batches_of(project: OpenProject, request: Request) -> Batches:
    """Gives the batches of the open project."""
    return workspace(request).batches


ProjectBatches = Annotated[Batches, Depends(batches_of)]


def batch_view(batch: Batch) -> BatchView:
    """Describes a batch with what has finished of it."""
    results = batch.results()
    return BatchView(
        id=batch.id,
        scenario=batch.scenario,
        seeds=Seeds(first=batch.first, count=batch.count),
        controllers=Controllers(**batch.controllers),
        done=len(results),
        total=batch.count,
        running=batch.running,
        cancelled=batch.cancelled,
        error=batch.error,
        summary=summarise(results, batch.names),
        battles=[
            BattleRow(seed=r.seed, result=r.result, reason=r.reason, turns=r.turns)
            for r in results
        ],
    )


def _check_controller(team: Team, name: str) -> None:
    if name not in CONTROLLERS:
        raise StudioError(
            f'No controller named "{name}"'
            if name != "manual"
            else "A batch needs a controller for every team, not manual",
            status=422,
            field=f"controllers.{team.value}",
        )


def _new_batch(project: Project, body: NewBatch) -> Batch:
    state = project.state()
    entry = find_entry(state, "scenarios", body.scenario)
    if entry.unplayable_reason is not None:
        raise StudioError(
            entry.unplayable_reason, status=422, field="scenario", path=entry.path
        )
    _check_controller(Team.PLAYER, body.controllers.player)
    _check_controller(Team.OPPONENT, body.controllers.opponent)
    units = Recorder(state.catalog, body.scenario, body.seeds.first).state.units
    return Batch(
        content_of(state.catalog, body.scenario),
        body.scenario,
        body.seeds.first,
        body.seeds.count,
        body.controllers.model_dump(),
        {unit.id: unit.name for unit in units.values()},
    )


@router.post("/batches")
def start_batch(
    body: NewBatch, project: OpenProject, batches: ProjectBatches
) -> BatchStarted:
    """Starts a batch and answers its id; the battles run in the background.

    A batch of the same scenario, running or finished, is cancelled and
    replaced. A scenario that cannot be played is refused (422), and so is a
    controller that is not registered, `manual` included (422, field
    `controllers.<team>`).
    """
    batch = _new_batch(project, body)
    batches.start(batch)
    return BatchStarted(id=batch.id)


@router.get("/batches/{batch_id}")
def get_batch(
    batch_id: str, project: OpenProject, batches: ProjectBatches
) -> BatchView:
    """Answers a batch with the battles finished so far."""
    return batch_view(batches.get(batch_id))


@router.get("/batches/{batch_id}/events")
def batch_events(
    batch_id: str, project: OpenProject, batches: ProjectBatches
) -> StreamingResponse:
    """Streams the progress of a batch as server-sent events.

    A `progress` event (`{done, total}`) each time a battle finishes, then one
    `finished` event (`{cancelled}`), after which the stream ends.
    """
    batch = batches.get(batch_id)

    def stream() -> Iterator[str]:
        for name, data in batch.events():
            yield f"event: {name}\ndata: {json.dumps(data)}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.delete("/batches/{batch_id}")
def cancel_batch(
    batch_id: str, project: OpenProject, batches: ProjectBatches
) -> BatchView:
    """Cancels a batch: the battles not started are not played.

    What had finished is kept. Cancelling a batch that is over changes nothing.
    """
    batch = batches.get(batch_id)
    batch.cancel()
    return batch_view(batch)


@router.get("/batches/{batch_id}/export")
def export_batch(
    batch_id: str, project: OpenProject, batches: ProjectBatches
) -> Response:
    """Answers the view of a batch as a JSON file to download."""
    batch = batches.get(batch_id)
    return Response(
        batch_view(batch).model_dump_json(indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="batch-{batch.scenario}.json"'
        },
    )


@router.post("/batches/{batch_id}/battles/{seed}/open")
def open_batch_battle(
    batch_id: str,
    seed: int,
    project: OpenProject,
    batches: ProjectBatches,
    sessions: Sessions,
) -> BattleView:
    """Starts a battle on the recording of one battle of a batch.

    Both teams are manual, the recorded commands are the history and the
    cursor is at the start.
    """
    batch = batches.get(batch_id)
    result = batch.result(seed)
    session = open_replay(
        f"Batch {batch.scenario}, seed {seed}", Replay.model_validate(result.replay)
    )
    sessions.add(session)
    return battle_view(session, project.state())
