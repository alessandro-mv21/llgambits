"""Serve the arena with `uv run python -m src.web.app`. No frontend build needed."""

import argparse
import logging
import re
import secrets
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from src.content.files import CONTENT_ROOT, USER_ROOT
from src.web.session import SINGULAR, ArenaSession

STATIC = Path(__file__).with_name("static")
LOGGER = logging.getLogger(__name__)


def create_app(
    content_root: Path = CONTENT_ROOT, user_root: Path = USER_ROOT
) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None)
    sessions: dict[str, tuple[ArenaSession, float]] = {}
    lock = threading.RLock()

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
        )
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        else:
            # revalidate the page and its scripts, so an edit is never stale
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.post("/api/session")
    def new_session():
        with lock:
            now = time.monotonic()
            for key, (_, touched) in list(sessions.items()):
                if now - touched > 86400:
                    del sessions[key]
            if len(sessions) >= 128:
                raise HTTPException(
                    503, "Too many active sessions. Restart the server or try later."
                )
            token = secrets.token_urlsafe(32)
            session = ArenaSession(content_root, user_root)
            sessions[token] = (session, now)
            return {
                "token": token,
                **session.snapshot(),
                "catalog": session.catalog_data(),
            }

    @app.post("/api/{operation}")
    def operate(operation: str, data: dict[str, Any], request: Request):
        token = request.headers.get("X-Session", "")
        with lock:
            if token not in sessions:
                raise HTTPException(
                    401, "Session expired. Reload the page to start a new battle."
                )
            session, _ = sessions[token]
            sessions[token] = (session, time.monotonic())
            try:
                if "draft" in data and not isinstance(data["draft"], dict):
                    raise ValueError("The content definition must be a JSON object.")
                if operation == "command":
                    return session.command(data)
                if operation == "preview":
                    return session.preview(data)
                if operation == "state":
                    return session.snapshot()
                if operation == "catalog":
                    session._read_content()
                    return session.catalog_data()
                session.check_revision(data["revision"])
                if operation == "start":
                    session._read_content()
                    scenario = (
                        session.scenario_from_draft(data["draft"])
                        if "draft" in data
                        else session.scenarios[data["id"]]
                    )
                    session.start_scenario(scenario)
                elif operation == "reset":
                    if not session.has_battle:
                        raise ValueError("No scenario selected.")
                    session.reset()
                elif operation in {"save", "delete"}:
                    kind = data["kind"]
                    if kind not in SINGULAR:
                        raise ValueError("Unknown content kind.")
                    item_id = (
                        data["draft"].get("id", "")
                        if operation == "save"
                        else data["id"]
                    )
                    if not isinstance(item_id, str) or not re.fullmatch(
                        r"[a-z0-9_]+", item_id
                    ):
                        raise ValueError(
                            "ID: use lowercase letters, numbers and underscores."
                        )
                    session._read_content()
                    if operation == "save":
                        getattr(session, f"save_{SINGULAR[kind]}_draft")(
                            data["draft"], is_new=data["is_new"]
                        )
                    else:
                        getattr(session, f"delete_{SINGULAR[kind]}")(item_id)
                    return {"catalog": session.catalog_data()}
                else:
                    raise HTTPException(404, "Unknown operation.")
                return {
                    **session.snapshot(),
                    "events": [],
                    "catalog": session.catalog_data(),
                }
            except (ValueError, KeyError, TypeError) as error:
                return JSONResponse(status_code=400, content={"detail": str(error)})
            except OSError:
                LOGGER.exception("Content file operation failed")
                return JSONResponse(
                    status_code=500,
                    content={
                        "detail": "Could not read or write content. Check server logs and directory permissions."
                    },
                )

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="llgambits · Arena & Workshop")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not args.no_browser:
        threading.Timer(
            0.8, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")
        ).start()
    uvicorn.run(create_app(), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
