"""Routes to list, create, copy and open projects."""

from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from src.studio.projects import Workspace

router = APIRouter(tags=["projects"])


class ProjectRef(BaseModel):
    """A project as the lists and the open routes name it.

    Attributes:
        name: Display name from its `project.json`.
        path: Absolute path of its folder.
    """

    name: str
    path: str


class ProjectList(BaseModel):
    """The projects the studio can offer.

    Attributes:
        projects_dir: Absolute path of the projects directory.
        projects: Valid projects found in it, sorted by name.
        recent: Recently opened projects, latest first.
    """

    projects_dir: str
    projects: list[ProjectRef]
    recent: list[ProjectRef]


class NewProject(BaseModel):
    """Body of the routes that create a project.

    Attributes:
        name: Display name, 1 to 80 characters; the folder is its slug.
    """

    name: str = Field(min_length=1, max_length=80)


class OpenProject(BaseModel):
    """Body of the route that opens a project.

    Attributes:
        path: Folder of the project; `~` is expanded.
    """

    path: str


def _workspace(request: Request) -> Workspace:
    return request.app.state.workspace


def _refs(entries: list[tuple[str, Path]]) -> list[ProjectRef]:
    return [ProjectRef(name=name, path=str(path)) for name, path in entries]


def _opened(workspace: Workspace) -> ProjectRef:
    assert workspace.path is not None and workspace.project_file is not None
    return ProjectRef(name=workspace.project_file.name, path=str(workspace.path))


@router.get("/projects")
def list_projects(request: Request) -> ProjectList:
    """Lists the projects of the projects directory and the recent ones."""
    workspace = _workspace(request)
    return ProjectList(
        projects_dir=str(workspace.projects_dir),
        projects=_refs(workspace.list_projects()),
        recent=_refs(workspace.recent_projects()),
    )


@router.post("/projects")
def create_project(body: NewProject, request: Request) -> ProjectRef:
    """Creates an empty project in the projects directory and opens it."""
    workspace = _workspace(request)
    workspace.create(body.name)
    return _opened(workspace)


@router.post("/projects/example")
def copy_example(body: NewProject, request: Request) -> ProjectRef:
    """Copies the example project to a new folder and opens the copy."""
    workspace = _workspace(request)
    workspace.copy_example(body.name)
    return _opened(workspace)


@router.post("/project/open")
def open_project(body: OpenProject, request: Request) -> ProjectRef:
    """Opens the existing project at the given folder."""
    workspace = _workspace(request)
    workspace.open(body.path)
    return _opened(workspace)
