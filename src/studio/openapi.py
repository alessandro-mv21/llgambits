"""Prints the OpenAPI description of the API.

Run with `uv run python -m src.studio.openapi`. The frontend generates its
TypeScript types from this output.
"""

import json

from src.studio.app import create_app
from src.studio.config import Settings


def main() -> None:
    """Prints the OpenAPI description as JSON on standard output."""
    print(json.dumps(create_app(Settings()).openapi(), indent=2))


if __name__ == "__main__":
    main()
