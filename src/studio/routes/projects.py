"""Routes to list, create, copy and open projects, and to see the open one."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from src.studio.project import Project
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


class ProjectSummary(BaseModel):
    """The open project at a glance.

    Attributes:
        name: Display name from its `project.json`.
        path: Absolute path of its folder.
        revision: Grows by one each time the files on disk change.
        counts: Number of content files of each kind, every kind present.
        problems: Number of problems in all the files.
    """

    name: str
    path: str
    revision: int
    counts: dict[str, int]
    problems: int


class RevisionView(BaseModel):
    """What a client polls to know whether to reload.

    The revision is a counter of the open project that starts at 1 for every
    project opened, so two projects can share a value: the path tells them
    apart.

    Attributes:
        revision: The project's revision (see `ProjectSummary`).
        path: Absolute path of the open project's folder.
    """

    revision: int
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


def _summary(project: Project) -> ProjectSummary:
    return ProjectSummary(
        name=project.file.name,
        path=str(project.root),
        revision=project.revision,
        counts=project.counts(),
        problems=len(project.problems),
    )


def current_project(request: Request) -> Project:
    """Gives the open project, up to date with its files, to the routes.

    Raises:
        StudioError: If no project is open (status 409).
    """
    return _workspace(request).current()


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
def create_project(body: NewProject, request: Request) -> ProjectSummary:
    """Creates an empty project in the projects directory and opens it."""
    workspace = _workspace(request)
    return _summary(workspace.create(body.name))


@router.post("/projects/example")
def copy_example(body: NewProject, request: Request) -> ProjectSummary:
    """Copies the example project to a new folder and opens the copy."""
    workspace = _workspace(request)
    return _summary(workspace.copy_example(body.name))


@router.post("/project/open")
def open_project(body: OpenProject, request: Request) -> ProjectSummary:
    """Opens the existing project at the given folder."""
    workspace = _workspace(request)
    return _summary(workspace.open(body.path))


@router.get("/project")
def get_project(
    project: Annotated[Project, Depends(current_project)],
) -> ProjectSummary:
    """Summarises the open project."""
    return _summary(project)


@router.get("/project/revision")
def get_revision(
    project: Annotated[Project, Depends(current_project)],
) -> RevisionView:
    """Gives the revision and the path of the open project, for polling for
    changes: a client reloads when either differs from what it knows."""
    return RevisionView(revision=project.revision, path=str(project.root))
