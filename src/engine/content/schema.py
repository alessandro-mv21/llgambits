"""JSON Schemas of the files of the engine.

A schema describes a file format for whoever writes the files by hand or with
a tool: one for each kind of content (`KINDS`), one for commands and one for
replays. They are the schemas of the models that load the files, so they are
always as strict as the engine: the keys are the ones the files use (aliases
such as `if` and `not`, not the names of the Python fields).
"""

from typing import Any

from src.engine.catalog import KINDS
from src.engine.defs.commands import COMMAND
from src.engine.replay import Replay

SCHEMA_KINDS = (*KINDS, "commands", "replays")
"""Names of the schemas: the kinds of content, then `commands` and `replays`."""


def schema_for(kind: str) -> dict[str, Any]:
    """Builds the JSON Schema of one kind of file.

    Args:
        kind: A kind of content (`skills`, `scenarios`...), `commands` (a
            command of any type) or `replays`.

    Returns:
        The schema, with the keys written as they are in the files.

    Raises:
        KeyError: If `kind` is not one of `SCHEMA_KINDS`.
    """
    if kind == "commands":
        return COMMAND.json_schema(by_alias=True)
    if kind == "replays":
        return Replay.model_json_schema(by_alias=True)
    return KINDS[kind].model_json_schema(by_alias=True)


def all_schemas() -> dict[str, dict[str, Any]]:
    """Builds the schemas of every kind of file.

    Returns:
        The schemas by name, in the order of `SCHEMA_KINDS`.
    """
    return {kind: schema_for(kind) for kind in SCHEMA_KINDS}
