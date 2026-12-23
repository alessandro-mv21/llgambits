"""Routes that change the library: new, duplicate, rename, delete and the trash.

Every body carries `project`, the folder of the project the client has open,
and every one is refused (409) when the server has another project open; that
check comes before anything else is looked at. Every answer carries the
project's `revision` after the change.
"""

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from src.engine.catalog import KINDS
from src.engine.content.writing import format_document
from src.studio.errors import StudioError
from src.studio.files import read_json_file
from src.studio.project import CONTENT_DIR, TRASH_DIR, Entry, Kind
from src.studio.routes.content import (
    SavedContent,
    file_of,
    find_entry,
    saved_content,
)
from src.studio.routes.deps import CurrentProject
from src.studio.templates import copy_id, new_id, template
from src.studio.writes import (
    check_id,
    create_content,
    list_trash,
    move_to_trash,
    rename_content,
    require_open,
    restore_from_trash,
)

router = APIRouter(tags=["library"])


class OnProject(BaseModel):
    """Body of the operations that need nothing but the project.

    Attributes:
        project: Absolute path of the project the client has open.
    """

    project: str


class CreateContent(OnProject):
    """Body of the route that creates a content.

    Attributes:
        name: Name of the new content.
        id: Its id, `[a-z0-9_]+`; None to make one from the name.
    """

    name: str
    id: str | None = None


class RenameContent(OnProject):
    """Body of the route that renames a content.

    Attributes:
        new_id: The id the content is to have, `[a-z0-9_]+`.
        apply: Whether to rename it; false only lists what it would change.
    """

    new_id: str
    apply: bool


class ContentFile(BaseModel):
    """A content file of the project, as the answer of a rename lists it.

    Attributes:
        path: The file, relative to the project folder.
        kind: Kind of content.
        id: Its id.
    """

    path: str
    kind: Kind
    id: str


class RenameResult(BaseModel):
    """What a rename changes, or changed.

    Attributes:
        files: The content files whose references to the content change,
            besides the file of the content itself.
        presentation: Whether `presentation.json` changes: it has a look for
            the content, which moves to the new id.
        unreadable: The content files that do not load as a valid content and
            have the content's id in their text, so their references cannot be
            followed and are not changed; they probably name the content.
        unreadable_presentation: Whether `presentation.json` is not valid JSON
            and has the content's id in its text, so that its look for the
            content, if it has one, is not moved.
        revision: The project's revision after the rename (the current one for
            a rename that is not applied).
    """

    files: list[ContentFile]
    presentation: bool
    unreadable: list[ContentFile]
    unreadable_presentation: bool
    revision: int


class Deleted(BaseModel):
    """Answer of the route that deletes a content.

    Attributes:
        entry: Name of its file in the trash, to restore it from.
        revision: The project's revision after the deletion.
    """

    entry: str
    revision: int


class TrashEntry(BaseModel):
    """A deleted content in the trash.

    Attributes:
        entry: Name of its file in the trash (`<id>--<time>.json`).
        kind: Kind of content.
        id: The id it had.
        name: The name the file gives; None if it has none.
        deleted_at: When it was deleted, in UTC.
    """

    entry: str
    kind: Kind
    id: str
    name: str | None
    deleted_at: datetime


def _files(entries: list[Entry]) -> list[ContentFile]:
    return [ContentFile(path=e.path, kind=e.kind, id=e.id) for e in entries]


@router.post("/content/{kind}")
def post_content(
    kind: str, body: CreateContent, project: CurrentProject
) -> SavedContent:
    """Creates a content from the template of its kind and answers with it.

    The template is the smallest definition of the kind that loads without
    problems; a scenario places a unit of the first unit model of the project
    (by id) if it has any, else one unit written in full. Without `id` the
    file is named after `name`, with a number added if the id is taken (409
    when the id is given and taken, 400 when it is not an id).
    """
    require_open(project, body.project, f"{CONTENT_DIR}/{kind}")
    if kind not in KINDS:
        raise StudioError(f'No kind of content named "{kind}"', status=404)
    state = project.state()
    if body.id is None:
        taken = {
            content_id for entry_kind, content_id in state.by_key if entry_kind == kind
        }
        content_id = new_id(body.name, taken)
    else:
        check_id(body.id, "id")
        content_id = body.id
    unit_model = min(state.catalog.units, default=None)
    data = template(kind, content_id, body.name, unit_model)
    create_content(project, kind, content_id, format_document(kind, data))
    return saved_content(project, kind, content_id)


@router.post("/content/{kind}/{content_id}/duplicate")
def post_duplicate(
    kind: str, content_id: str, body: OnProject, project: CurrentProject
) -> SavedContent:
    """Copies a content under a new id and answers with the copy.

    The copy's id is the original's plus `_copy` (and a number if that is
    taken) and its name is the original's plus ` (copy)`. A file that is not a
    JSON object cannot be copied (400).
    """
    require_open(project, body.project, file_of(kind, content_id))
    state = project.state()
    entry = find_entry(state, kind, content_id)
    try:
        _, data = read_json_file(project.root / entry.path)
    except OSError as error:
        raise StudioError(
            f"{entry.path} cannot be read: {error.strerror or error}",
            status=404,
            path=entry.path,
        ) from error
    if not isinstance(data, dict):
        raise StudioError(
            f"{entry.path} is not a JSON object, so it cannot be copied",
            path=entry.path,
        )
    taken = {other for entry_kind, other in state.by_key if entry_kind == kind}
    duplicate_id = copy_id(content_id, taken)
    name = data.get("name")
    copy = data | {
        "id": duplicate_id,
        "name": f"{name if isinstance(name, str) else content_id} (copy)",
    }
    create_content(project, kind, duplicate_id, format_document(kind, copy))
    return saved_content(project, kind, duplicate_id)


@router.post("/content/{kind}/{content_id}/rename")
def post_rename(
    kind: str, content_id: str, body: RenameContent, project: CurrentProject
) -> RenameResult:
    """Lists, or does, the rename of a content and of what refers to it.

    Renaming moves the file to the new id and rewrites the references to the
    old id in the other files; applying it is all or nothing. Refused when the
    new id is not an id (400) or is taken (409).
    """
    require_open(project, body.project, file_of(kind, content_id))
    state = project.state()
    entry = find_entry(state, kind, content_id)
    plan = rename_content(project, state, entry, body.new_id, body.apply)
    if body.apply:
        project.refresh()
    return RenameResult(
        files=_files([rewrite.entry for rewrite in plan.rewrites]),
        presentation=plan.presentation is not None,
        unreadable=_files(plan.unreadable),
        unreadable_presentation=plan.presentation_unreadable,
        revision=project.state().revision,
    )


@router.delete("/content/{kind}/{content_id}")
def delete_content(
    kind: str, content_id: str, body: OnProject, project: CurrentProject
) -> Deleted:
    """Moves a content to the trash, unless another content uses it (409).

    The users are listed in the `details` of the error, one `kind/id` per line.
    """
    require_open(project, body.project, file_of(kind, content_id))
    state = project.state()
    entry = find_entry(state, kind, content_id)
    users = state.used_by_of(kind, content_id)
    if users:
        count = f"{len(users)} content{'s' if len(users) > 1 else ''}"
        raise StudioError(
            f"{entry.name or entry.id} is used by {count}",
            status=409,
            path=entry.path,
            details="\n".join(f"{user_kind}/{user_id}" for user_kind, user_id in users),
        )
    trashed = move_to_trash(project, entry)
    project.refresh()
    return Deleted(entry=trashed, revision=project.state().revision)


@router.get("/trash")
def get_trash(project: CurrentProject) -> list[TrashEntry]:
    """Lists the deleted contents, newest first."""
    return [
        TrashEntry(
            entry=item.entry,
            kind=item.kind,
            id=item.id,
            name=item.name,
            deleted_at=item.deleted_at,
        )
        for item in list_trash(project)
    ]


@router.post("/trash/{entry}/restore")
def post_restore(entry: str, body: OnProject, project: CurrentProject) -> SavedContent:
    """Moves a deleted content back and answers with it.

    Refused (409) when a content with its id exists again, so that nothing is
    overwritten.
    """
    require_open(project, body.project, f"{TRASH_DIR}/{entry}")
    kind, content_id = restore_from_trash(project, entry)
    return saved_content(project, kind, content_id)
