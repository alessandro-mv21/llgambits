"""What the routes take from the application: its workspace and open project."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Query, Request

from src.studio.project import Project
from src.studio.projects import Workspace
from src.studio.writes import require_open


def workspace(request: Request) -> Workspace:
    """Gives the application's workspace."""
    return request.app.state.workspace


def current_project(request: Request) -> Project:
    """Gives the open project, up to date with its files, to the routes.

    Raises:
        StudioError: If no project is open (status 409).
    """
    return workspace(request).current()


CurrentProject = Annotated[Project, Depends(current_project)]
"""The open project, as a parameter of a route."""


def open_project_for(path: str) -> Callable[..., Project]:
    """Makes the dependency of the routes of one area that take `project`.

    The routes of a battle, a replay or a batch take the folder of the project
    the client has open as the query parameter `project`, and are refused when
    it is not the open one. A route declares the dependency once and has the
    sessions it uses (`Sessions`, `ProjectBatches`) independent of it, so the
    refusal always names the route's own area whatever the order of the
    parameters.

    Args:
        path: The area the routes are about, for the error's `path`
            (`battles`, `replays`, `batches`).

    Returns:
        A dependency that gives the open project, or raises `StudioError` (409)
        if no project is open or `project` is not its folder.
    """

    def checked_project(
        project: CurrentProject, requested: Annotated[str, Query(alias="project")]
    ) -> Project:
        require_open(project, requested, path)
        return project

    return checked_project
