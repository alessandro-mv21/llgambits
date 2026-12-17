"""Prints the schemas the studio's forms and presentation are built from.

Run with `uv run python -m src.studio.schemas`. The frontend commits the
output as `studio/src/lib/content/schemas.json` and generates its TypeScript
types from it.
"""

import json
from typing import Any

from src.engine.catalog import KINDS
from src.engine.content.schema import schema_for
from src.engine.defs.reactions import EVENT_FILTERS
from src.studio.presentation import PresentationFile


def content_schemas() -> dict[str, Any]:
    """Builds what a form needs to know about the content files.

    Returns:
        `kinds`, the JSON Schema of each kind of content by name, with the
        annotations of `src.engine.content.schema`; `presentation`, the JSON
        Schema of `presentation.json`; and `event_filters`, the fields of a
        trigger that can match each event, sorted by name.
    """
    return {
        "kinds": {kind: schema_for(kind) for kind in KINDS},
        "presentation": PresentationFile.model_json_schema(),
        "event_filters": {
            event: sorted(filters) for event, filters in EVENT_FILTERS.items()
        },
    }


def main() -> None:
    """Prints the schemas as JSON on standard output."""
    print(json.dumps(content_schemas(), indent=2))


if __name__ == "__main__":
    main()
