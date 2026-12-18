"""The FastAPI application of the studio."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path, PurePosixPath

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.studio.config import Settings
from src.studio.errors import ErrorResponse, error_response, register_error_handlers
from src.studio.hosts import HostCheck, allowed_hosts
from src.studio.projects import Workspace
from src.studio.routes import (
    assets,
    batches,
    battles,
    content,
    library,
    presentation,
    projects,
    replays,
    scenarios,
)

API_PREFIX = "/api"

NOT_BUILT_PAGE = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Studio</title></head>
<body>
<p>The studio's interface is not built. Run:
<code>npm --prefix studio ci &amp;&amp; npm --prefix studio run build</code></p>
</body>
</html>
"""


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Cancels the running batches when the server stops.

    Their worker processes would otherwise keep the server from exiting until
    the pending battles were played.
    """
    yield
    app.state.workspace.batches.clear()


def create_app(settings: Settings) -> FastAPI:
    """Builds the studio application.

    Requests whose `Host` is not one the server answers to are refused (see
    `src.studio.hosts`). The API, its interactive documentation (`/api/docs`)
    and its OpenAPI description (`/api/openapi.json`) live under `/api`;
    routers are added here with `app.include_router`. Any other GET or HEAD
    path that matches no route is answered by the single-page fallback: a file
    of `settings.frontend_dir` when there is one, else its `index.html` (never
    cached by the browser, so a new build is picked up), else a page saying
    that the interface is not built. An unknown `/api` path, and an unknown
    file (under `/assets/` or with a file extension), is a 404 in the error
    shape rather than a page.

    Args:
        settings: Host, folders and options of the server.

    Returns:
        The application, ready to be served by uvicorn or a test client.
    """
    app = FastAPI(
        lifespan=_lifespan,
        title="llgambits studio",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
        openapi_url=f"{API_PREFIX}/openapi.json",
        # Every error has the error shape, validation errors included; a
        # "default" response also stops FastAPI adding its own 422 entry.
        responses={"default": {"model": ErrorResponse}},
    )
    app.state.settings = settings
    app.state.workspace = Workspace(settings)
    register_error_handlers(app)
    app.add_middleware(HostCheck, allowed=allowed_hosts(settings))

    app.include_router(projects.router, prefix=API_PREFIX)
    app.include_router(assets.router, prefix=API_PREFIX)
    app.include_router(content.router, prefix=API_PREFIX)
    app.include_router(library.router, prefix=API_PREFIX)
    app.include_router(scenarios.router, prefix=API_PREFIX)
    app.include_router(presentation.router, prefix=API_PREFIX)
    app.include_router(battles.router, prefix=API_PREFIX)
    app.include_router(replays.router, prefix=API_PREFIX)
    app.include_router(batches.router, prefix=API_PREFIX)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        """Answers while the server is up."""
        return {"status": "ok"}

    @app.exception_handler(404)
    async def on_not_found(request: Request, error: StarletteHTTPException) -> Response:
        path = request.url.path
        is_api = path == API_PREFIX or path.startswith(API_PREFIX + "/")
        if is_api or request.method not in ("GET", "HEAD"):
            return error_response("Not found", status=404)
        return _serve_frontend(settings, path)

    return app


def _serve_frontend(settings: Settings, path: str) -> Response:
    """Serves a built file for `path`, falling back to the app's entry page."""
    root = settings.frontend_dir.resolve()
    index = root / "index.html"
    if not index.is_file():
        return HTMLResponse(NOT_BUILT_PAGE)
    try:
        candidate = (root / path.lstrip("/")).resolve()
    except ValueError:  # e.g. an embedded null character
        return _index_page(index)
    if candidate == index:
        return _index_page(index)
    if candidate.is_file() and candidate.is_relative_to(root):
        return FileResponse(candidate)
    if _is_file_path(path):
        return error_response("Not found", status=404)
    return _index_page(index)


def _is_file_path(path: str) -> bool:
    """Tells whether a path asks for a file rather than for a page of the app.

    It does when it is under `/assets/` or its last segment has an extension
    (`/favicon.ico`, `/assets/app.js`); such a path that matches nothing must
    not be answered with the app's page.
    """
    return path.startswith("/assets/") or "." in PurePosixPath(path).name


def _index_page(index: Path) -> Response:
    """The app's entry page, which the browser must revalidate on every visit.

    Its scripts have hashed names, so an old copy would point to files that a
    new build removed.
    """
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
