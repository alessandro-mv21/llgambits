"""The frontend's committed OpenAPI file must describe the current API."""

import json

from src.studio.app import create_app
from src.studio.config import REPO_ROOT, Settings

OPENAPI_FILE = REPO_ROOT / "studio" / "src" / "lib" / "api" / "openapi.json"


def test_committed_openapi_matches_the_app() -> None:
    """Fails when the API changed and `npm run gen:api` was not run.

    The files are compared as parsed JSON, so formatting does not matter.
    """
    committed = json.loads(OPENAPI_FILE.read_text(encoding="utf-8"))
    assert committed == create_app(Settings()).openapi(), (
        "studio/src/lib/api/openapi.json is stale: run `npm --prefix studio "
        "run gen:api` and commit the result."
    )


def test_every_operation_declares_the_error_shape() -> None:
    """Errors are described by `ErrorResponse`; FastAPI's own 422 is gone."""
    description = create_app(Settings()).openapi()
    assert "HTTPValidationError" not in description["components"]["schemas"]
    for path, operations in description["paths"].items():
        for method, operation in operations.items():
            default = operation["responses"]["default"]
            ref = default["content"]["application/json"]["schema"]["$ref"]
            assert ref.endswith("/ErrorResponse"), f"{method} {path}"
            assert "422" not in operation["responses"], f"{method} {path}"
