"""Routes to read the contents of the open project and its problems, and to save them."""

from typing import Any, cast

from fastapi import APIRouter
from pydantic import BaseModel

from src.engine.catalog import KINDS
from src.engine.content.sentences import catalog_namer, describe_entries, summarize
from src.engine.content.writing import content_hash
from src.studio.errors import StudioError
from src.studio.files import read_json_file
from src.studio.project import Entry, Kind, Problem, Project, ProjectState
from src.studio.routes.deps import CurrentProject
from src.studio.writes import require_open, save_content

router = APIRouter(tags=["content"])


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
        hash: Names this version of the file: a save says which hash it
            started from, so that it can tell whether the file changed since.
        data: The file parsed, None if it is not valid JSON or not valid
            UTF-8.
        summary: What the content is and does, in a sentence or two; None when
            the file does not load as a valid definition.
        sentences: A sentence for each entry of the content's lists, by the
            path of the entry (`effects[0]`); None for an entry that is
            incomplete or invalid. Empty when `data` is not an object.
        problems: The problems of the file.
        uses: The contents it names.
        used_by: The contents that name it.
    """

    kind: Kind
    id: str
    path: str
    text: str
    hash: str
    data: Any | None
    summary: str | None
    sentences: dict[str, str | None]
    problems: list[Problem]
    uses: list[ContentRef]
    used_by: list[ContentRef]


class SavedContent(ContentView):
    """A content after it was written: its view, from the file as written.

    Attributes:
        revision: The project's revision after the write.
    """

    revision: int


class SaveContent(BaseModel):
    """Body of the route that saves a content.

    Attributes:
        project: Absolute path of the project the client has open; the save is
            refused if the server has another one open.
        base_hash: `hash` of the view the edit started from.
        data: The whole document. Its `id`, if present, must be the content's.
        force: Whether to overwrite a file that is no longer the version
            `base_hash` names.
    """

    project: str
    base_hash: str
    data: dict[str, Any]
    force: bool = False


def _refs(keys: list[tuple[str, str]]) -> list[ContentRef]:
    return [
        ContentRef(kind=cast(Kind, kind), id=content_id) for kind, content_id in keys
    ]


def file_of(kind: str, content_id: str) -> str:
    """Names the file a content would have, relative to the project folder."""
    return f"content/{kind}/{content_id}.json"


def find_entry(state: ProjectState, kind: str, content_id: str) -> Entry:
    """Finds the entry of a content or fails with a 404."""
    entry = state.entry(kind, content_id)
    if entry is None:
        if kind in KINDS:
            message = f'No {kind} named "{content_id}"'
        else:
            message = f'No kind of content named "{kind}"'
        raise StudioError(message, status=404, path=file_of(kind, content_id))
    return entry


def content_view(project: Project, state: ProjectState, entry: Entry) -> ContentView:
    """Reads the file of an entry and describes it, all from one `state`."""
    try:
        text, data = read_json_file(project.root / entry.path)
    except OSError as error:
        raise StudioError(
            f"{entry.path} cannot be read: {error.strerror or error}",
            status=404,
            path=entry.path,
        ) from error
    name = catalog_namer(state.catalog)
    definition = getattr(state.catalog, entry.kind).get(entry.id)
    return ContentView(
        kind=entry.kind,
        id=entry.id,
        path=entry.path,
        text=text,
        hash=content_hash(text),
        data=data,
        summary=None if definition is None else summarize(definition, name),
        sentences=(
            describe_entries(entry.kind, data, name) if isinstance(data, dict) else {}
        ),
        problems=state.problems_of(entry.path),
        uses=_refs(state.uses_of(entry.kind, entry.id)),
        used_by=_refs(state.used_by_of(entry.kind, entry.id)),
    )


def saved_content(project: Project, kind: str, content_id: str) -> SavedContent:
    """Describes a content that was just written, after reloading the project.

    Args:
        project: The open project.
        kind: Kind of the content.
        content_id: Its id.

    Returns:
        Its view from the file as it is now, with the revision of the reload.

    Raises:
        StudioError: If the project has no such content (status 404).
    """
    project.refresh()
    state = project.state()
    view = content_view(project, state, find_entry(state, kind, content_id))
    return SavedContent(**view.model_dump(), revision=state.revision)


@router.get("/library")
def get_library(project: CurrentProject) -> list[Entry]:
    """Lists every content file of the open project, with its problems."""
    return project.state().entries


@router.get("/problems")
def get_problems(project: CurrentProject) -> list[Problem]:
    """Lists the problems of every file, ordered by path then field."""
    return project.state().problems


@router.get("/content/{kind}/{content_id}")
def get_content(kind: str, content_id: str, project: CurrentProject) -> ContentView:
    """Gives a content file, its problems and its references."""
    state = project.state()
    return content_view(project, state, find_entry(state, kind, content_id))


@router.put("/content/{kind}/{content_id}")
def put_content(
    kind: str, content_id: str, body: SaveContent, project: CurrentProject
) -> SavedContent:
    """Saves a content over its file and answers with the file as written.

    The file is written in the stable form of the engine, also when the data
    has problems: they are reported in the answer, not refused. The answer is
    the view of the content that a GET would give now, with the new revision.
    A save is refused (409) when it is for another project than the open one
    (checked first, before the content is looked up), or when the file is no
    longer the version `base_hash` names (unless `force`); the id of a content
    never changes here (400).
    """
    require_open(project, body.project, file_of(kind, content_id))
    entry = find_entry(project.state(), kind, content_id)
    save_content(project, entry, body.data, body.base_hash, body.force)
    return saved_content(project, kind, content_id)
