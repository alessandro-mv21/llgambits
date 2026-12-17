"""The frontend's committed area fixture must hold the engine's current cells."""

import json

from src.studio.config import REPO_ROOT
from tests.studio.area_fixture import engine_cells

FIXTURE_FILE = REPO_ROOT / "studio" / "src" / "lib" / "forms" / "area.fixture.json"


def test_committed_fixture_matches_the_engine() -> None:
    """Fails when `space.py` changed and the fixture was not regenerated.

    The files are compared as parsed JSON, so formatting does not matter.
    """
    committed = json.loads(FIXTURE_FILE.read_text(encoding="utf-8"))
    assert committed == engine_cells(), (
        "studio/src/lib/forms/area.fixture.json is stale: run "
        "`npm --prefix studio run gen:area`."
    )
