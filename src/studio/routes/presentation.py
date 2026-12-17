"""Routes to read and save the project's presentation (`presentation.json`)."""

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from src.studio.presentation import PRESENTATION_FILE
from src.studio.project import Problem
from src.studio.routes.deps import CurrentProject
from src.studio.writes import require_open, save_presentation

router = APIRouter(tags=["presentation"])


class PresentationView(BaseModel):
    """The presentation of the project with what the studio knows about it.

    Attributes:
        data: What could be read of the file, shaped as `PresentationFile`
            (its schema is in the schemas file): the entries that validate (see
            `read_presentation`), an empty presentation when there is no file.
            A value that is not set is left out.
        hash: Names this version of the file's text: a save says which hash it
            started from, so that it can tell whether the file changed since.
        problems: The problems of the file, each with the path of its entry in
            `field`; also listed among the project's problems.
        revision: The project's revision this view comes from.
    """

    data: dict[str, Any]
    hash: str
    problems: list[Problem]
    revision: int


class SavePresentation(BaseModel):
    """Body of the route that saves the presentation.

    Attributes:
        project: Absolute path of the project the client has open; the save is
            refused if the server has another one open.
        base_hash: `hash` of the view the edit started from.
        data: The whole document.
        force: Whether to overwrite a file that is no longer the version
            `base_hash` names.
    """

    project: str
    base_hash: str
    data: dict[str, Any]
    force: bool = False


@router.get("/presentation")
def get_presentation(project: CurrentProject) -> PresentationView:
    """Gives the presentation as the project last loaded it."""
    state = project.state()
    return PresentationView(
        data=state.presentation.model_dump(mode="json", exclude_none=True),
        hash=state.presentation_hash,
        problems=state.problems_of(PRESENTATION_FILE),
        revision=state.revision,
    )


@router.put("/presentation")
def put_presentation(
    body: SavePresentation, project: CurrentProject
) -> PresentationView:
    """Saves the presentation over its file and answers with the file as written.

    The file is written in the stable form of the content files, also when the
    data has problems: they are reported in the answer, not refused. The answer
    is the view that a GET would give now, with the new revision. A save is
    refused (409) when it is for another project than the open one (checked
    first), or when the file is no longer the version `base_hash` names (unless
    `force`). A file that does not exist yet is the version whose hash is that
    of an empty text, which a GET gives.
    """
    require_open(project, body.project, PRESENTATION_FILE)
    save_presentation(project, body.data, body.base_hash, body.force)
    project.refresh()
    return get_presentation(project)
