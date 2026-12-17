"""The frontend's committed content schemas must describe the current engine."""

import json

from src.studio.config import REPO_ROOT
from src.studio.schemas import content_schemas

SCHEMAS_FILE = REPO_ROOT / "studio" / "src" / "lib" / "content" / "schemas.json"


def test_committed_schemas_match_the_engine() -> None:
    """Fails when the engine's schemas changed and `npm run gen:content` was not run.

    The files are compared as parsed JSON, so formatting does not matter.
    """
    committed = json.loads(SCHEMAS_FILE.read_text(encoding="utf-8"))
    assert committed == content_schemas(), (
        "studio/src/lib/content/schemas.json is stale: run "
        "`npm --prefix studio run gen:content`."
    )
