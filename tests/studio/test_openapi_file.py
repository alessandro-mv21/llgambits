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
