"""Errors of the API and their one JSON shape.

Every error response has the body::

    {"error": {"message": str, "path": str | null,
               "field": str | null, "details": str | null}}

`message` is a sentence for the user. `path` names the file or folder the error
is about, `field` the request field. `details` carries more than the message
says, behind a toggle in the interface: the exception text of an unexpected
error, or the list of what stops an operation (the contents that use the one
being deleted). A traceback is never sent: it goes to the server log.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class ErrorBody(BaseModel):
    """The `error` object of an error response (see the module docstring)."""

    message: str
    path: str | None
    field: str | None
    details: str | None


class ErrorResponse(BaseModel):
    """The JSON body of every error response; declared in the OpenAPI description."""

    error: ErrorBody


class StudioError(Exception):
    """An error the user can understand and act on.

    Attributes:
        message: What went wrong, in words.
        status: HTTP status of the response.
        path: File or folder the error is about, if any.
        field: Request field the error is about, if any.
        details: Further text for the interface to show on demand, if any.
    """

    def __init__(
        self,
        message: str,
        *,
        status: int = 400,
        path: str | None = None,
        field: str | None = None,
        details: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.path = path
        self.field = field
        self.details = details


def error_response(
    message: str,
    *,
    status: int,
    path: str | None = None,
    field: str | None = None,
    details: str | None = None,
) -> JSONResponse:
    """Builds a response with the error shape."""
    body = {
        "error": {
            "message": message,
            "path": path,
            "field": field,
            "details": details,
        }
    }
    return JSONResponse(body, status_code=status)


def register_error_handlers(app: FastAPI) -> None:
    """Makes `app` answer every error with the error shape.

    Covers `StudioError`, request validation errors (status 422, `field` the
    first error's location joined by dots), HTTP errors raised by the framework
    and any other exception (status 500, logged with its traceback).
    """

    @app.exception_handler(StudioError)
    async def on_studio_error(_: Request, error: StudioError) -> JSONResponse:
        return error_response(
            error.message,
            status=error.status,
            path=error.path,
            field=error.field,
            details=error.details,
        )

    @app.exception_handler(RequestValidationError)
    async def on_invalid_request(
        _: Request, error: RequestValidationError
    ) -> JSONResponse:
        errors = error.errors()
        field = ".".join(str(part) for part in errors[0]["loc"]) if errors else None
        return error_response("Invalid request", status=422, field=field)

    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(_: Request, error: StarletteHTTPException) -> JSONResponse:
        message = "Not found" if error.status_code == 404 else str(error.detail)
        return error_response(message, status=error.status_code)

    @app.exception_handler(Exception)
    async def on_unexpected_error(request: Request, error: Exception) -> JSONResponse:
        logger.exception("Unexpected error on %s %s", request.method, request.url.path)
        return error_response(
            "Something went wrong", status=500, details=str(error) or repr(error)
        )
