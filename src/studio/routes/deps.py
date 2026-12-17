"""What the routes take from the application: its workspace and open project."""

from typing import Annotated

from fastapi import Depends, Request

from src.studio.project import Project
from src.studio.projects import Workspace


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
