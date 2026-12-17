"""Routes to list, create, copy and open projects, and to see the open one."""

from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, StrictInt

from src.studio.project import PROJECT_FILE, Project, ProjectFile, TeamColours
from src.studio.routes.deps import CurrentProject, workspace
from src.studio.writes import require_open, save_settings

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


class ProjectSettings(BaseModel):
    """What the settings of a project hold.

    Attributes:
        name: Display name, 1 to 80 characters.
        seed: Seed of the random numbers of the project's simulations.
        team_colours: Colours of the two teams on the board.
    """

    name: str = Field(min_length=1, max_length=80)
    seed: StrictInt
    team_colours: TeamColours


class SaveSettings(ProjectSettings):
    """Body of the route that saves the project's settings.

    Attributes:
        project: Absolute path of the project the client has open; the save is
            refused if the server has another one open.
    """

    project: str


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


def _refs(entries: list[tuple[str, Path]]) -> list[ProjectRef]:
    return [ProjectRef(name=name, path=str(path)) for name, path in entries]


def _summary(project: Project) -> ProjectSummary:
    state = project.state()
    return ProjectSummary(
        name=state.file.name,
        path=str(project.root),
        revision=state.revision,
        counts=state.counts(),
        problems=len(state.problems),
    )


@router.get("/projects")
def list_projects(request: Request) -> ProjectList:
    """Lists the projects of the projects directory and the recent ones."""
    projects = workspace(request)
    return ProjectList(
        projects_dir=str(projects.projects_dir),
        projects=_refs(projects.list_projects()),
        recent=_refs(projects.recent_projects()),
    )


@router.post("/projects")
def create_project(body: NewProject, request: Request) -> ProjectSummary:
    """Creates an empty project in the projects directory and opens it."""
    return _summary(workspace(request).create(body.name))


@router.post("/projects/example")
def copy_example(body: NewProject, request: Request) -> ProjectSummary:
    """Copies the example project to a new folder and opens the copy."""
    return _summary(workspace(request).copy_example(body.name))


@router.post("/project/open")
def open_project(body: OpenProject, request: Request) -> ProjectSummary:
    """Opens the existing project at the given folder."""
    return _summary(workspace(request).open(body.path))


@router.get("/project")
def get_project(project: CurrentProject) -> ProjectSummary:
    """Summarises the open project."""
    return _summary(project)


@router.get("/project/revision")
def get_revision(project: CurrentProject) -> RevisionView:
    """Gives the revision and the path of the open project, for polling for
    changes: a client reloads when either differs from what it knows."""
    return RevisionView(revision=project.state().revision, path=str(project.root))


@router.get("/project/settings")
def get_settings(project: CurrentProject) -> ProjectSettings:
    """Gives the settings of the open project, as its `project.json` holds them."""
    file = project.state().file
    return ProjectSettings(
        name=file.name, seed=file.seed, team_colours=file.team_colours
    )


@router.put("/project/settings")
def put_settings(body: SaveSettings, project: CurrentProject) -> ProjectSummary:
    """Saves the project's name, seed and team colours over its `project.json`.

    The file is rewritten whole, in the layout of the other files, and the
    answer is the summary a GET of the project would give now, with the new
    revision. A save is refused (409) when it is for another project than the
    open one.
    """
    require_open(project, body.project, PROJECT_FILE)
    save_settings(
        project,
        ProjectFile(
            format=1, name=body.name, seed=body.seed, team_colours=body.team_colours
        ),
    )
    project.refresh()
    return _summary(project)
