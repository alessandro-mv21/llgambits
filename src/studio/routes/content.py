"""Routes to read the contents of the open project and its problems."""

import json
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from src.engine.catalog import KINDS
from src.studio.errors import StudioError
from src.studio.project import Entry, Kind, Problem, Project
from src.studio.routes.projects import current_project

router = APIRouter(tags=["content"])

CurrentProject = Annotated[Project, Depends(current_project)]


class ContentRef(BaseModel):
    """A content named by its kind and id."""

    kind: Kind
    id: str


class ContentView(BaseModel):
    """A content file with what the studio knows about it.

    Attributes:
        kind: Kind of content.
        id: Id of the content, the name of its file without `.json`.
        path: The file, relative to the project folder.
        text: The file as it is, decoded as UTF-8; bytes that are not valid
            UTF-8 appear as replacement characters.
        data: The file parsed, None if it is not valid JSON or not valid
            UTF-8.
        problems: The problems of the file.
        uses: The contents it names.
        used_by: The contents that name it.
    """

    kind: Kind
    id: str
    path: str
    text: str
    data: Any | None
    problems: list[Problem]
    uses: list[ContentRef]
    used_by: list[ContentRef]


def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} is not valid JSON")


def _refs(keys: list[tuple[str, str]]) -> list[ContentRef]:
    return [
        ContentRef(kind=cast(Kind, kind), id=content_id) for kind, content_id in keys
    ]


@router.get("/library")
def get_library(project: CurrentProject) -> list[Entry]:
    """Lists every content file of the open project, with its problems."""
    return project.entries


@router.get("/problems")
def get_problems(project: CurrentProject) -> list[Problem]:
    """Lists the problems of every file, ordered by path then field."""
    return project.problems


@router.get("/content/{kind}/{content_id}")
def get_content(kind: str, content_id: str, project: CurrentProject) -> ContentView:
    """Gives a content file, its problems and its references."""
    entry = project.entry(kind, content_id)
    if entry is None:
        if kind in KINDS:
            message = f'No {kind} named "{content_id}"'
        else:
            message = f'No kind of content named "{kind}"'
        raise StudioError(message, status=404, path=f"content/{kind}/{content_id}.json")
    try:
        raw = (project.root / entry.path).read_bytes()
    except OSError as error:
        raise StudioError(
            f"{entry.path} cannot be read: {error.strerror or error}",
            status=404,
            path=entry.path,
        ) from error
    data: Any = None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("utf-8", errors="replace")
    else:
        try:
            data = json.loads(text, parse_constant=_reject_constant)
        except ValueError, RecursionError:
            pass
    return ContentView(
        kind=entry.kind,
        id=content_id,
        path=entry.path,
        text=text,
        data=data,
        problems=project.problems_of(entry.path),
        uses=_refs(project.uses(kind, content_id)),
        used_by=_refs(project.used_by(kind, content_id)),
    )
