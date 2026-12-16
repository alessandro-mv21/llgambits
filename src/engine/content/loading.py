"""Loading of content files and their validation.

Contents live in folders named after their kind, one JSON file each, under
the `content` folder of a project:

    examples/sampler/content/skills/fireball.json
    examples/sampler/content/scenarios/tower.json

`read_documents` reads the files of some roots. `check_documents` validates the
documents, gathers those that pass in a catalog and checks what the contents
name in each other (`check_catalog`), reporting every problem; `build_catalog`
is the same but refuses to return a catalog if there is any.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import Any, cast

from pydantic import ValidationError

from src.engine.catalog import KINDS, Catalog
from src.engine.constants import FORMAT_VERSION
from src.engine.content.errors import (
    ContentError,
    ContentErrors,
    validation_problems,
)
from src.engine.content.validate import check_catalog
from src.engine.defs.content import (
    ContentDef,
    ElementDef,
    PassiveDef,
    ResourceDef,
    SkillDef,
    StatusDef,
    UnitDef,
    ZoneDef,
)
from src.engine.defs.scenario import ScenarioDef

ROOT = Path(__file__).resolve().parents[3]
"""Folder of the project."""

DEFAULT_ROOTS = (ROOT / "examples" / "sampler" / "content",)
"""Where contents are read from by default: the example project."""


@dataclass(frozen=True)
class Document:
    """Content of a file, as read and not yet validated.

    Attributes:
        kind: Kind of content, a key of `KINDS`.
        path: Where it comes from, for the errors; the name of the file must
            be the id of the content.
        data: What the file holds once parsed.
    """

    kind: str
    path: str
    data: object


def read_documents(
    roots: Sequence[Path],
) -> tuple[list[Document], list[ContentError]]:
    """Reads the content files found under some roots.

    A root holds a folder for each kind of content (`skills`, `scenarios`...).
    Files are read kind by kind, in the order of `KINDS`; within a kind, root
    by root in the order given, and by file name within a root. Whatever is
    not a `*.json` file in a folder of a kind is ignored, and so are the
    other folders.

    Args:
        roots: Folders to read from.

    Returns:
        The documents of the files that hold valid JSON, and one error for
        each file that cannot be read or parsed.
    """
    documents: list[Document] = []
    errors: list[ContentError] = []
    for kind in KINDS:
        for root in roots:
            folder = root / kind
            if not folder.is_dir():
                continue
            for path in sorted(folder.glob("*.json")):
                if not path.is_file():
                    continue
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError, RecursionError) as error:
                    errors.append(ContentError(str(path), "", f"invalid JSON: {error}"))
                else:
                    documents.append(Document(kind, str(path), data))
    return documents, errors


def _check_format(data: dict[str, Any]) -> str | None:
    """Describes what is wrong with the version of the format of a document.

    Args:
        data: The fields of the document.

    Returns:
        The reason, or None if the version is the expected one.
    """
    version = data.get("format")
    if type(version) is int and version == FORMAT_VERSION:
        return None
    seen = "missing" if "format" not in data else json.dumps(version)
    return f"format {seen}, expected {FORMAT_VERSION}"


def check_documents(
    documents: Sequence[Document],
) -> tuple[Catalog, tuple[ContentError, ...]]:
    """Validates documents and gathers those that pass in a catalog.

    For each document, in order: it has to be a JSON object; its `format` has
    to be the current one, or the document is skipped; it has to pass the
    validation of its kind, which is strict (a number is not a string, nor a
    boolean, nor a float with a fraction: `"80"`, `true` and `100.0` are not
    integers); its file name has to be its id; and no document of
    the same kind before it may have the same id. The documents that pass are
    then checked together for the ids they name and where they use them (see
    `check_catalog`): a document that failed before is not in the catalog, so
    naming it is naming an unknown id. Every problem of every document is
    reported, not only the first; those of single documents come first.

    Args:
        documents: Documents to load. Contents appear in the catalog in this
            order.

    Returns:
        The catalog of the documents that passed the validation of their own
        file (not necessarily the check of what they name), and every error of
        all the levels, those of single documents first. Contents that name an
        unknown id are in the catalog all the same, so it is not safe to run a
        battle on it unless there are no errors.
    """
    errors: list[ContentError] = []
    loaded: dict[str, dict[str, ContentDef]] = {kind: {} for kind in KINDS}
    paths: dict[tuple[str, str], str] = {}
    for document in documents:
        data = document.data
        if not isinstance(data, dict):
            errors.append(ContentError(document.path, "", "expected a JSON object"))
            continue
        fields = cast(dict[str, Any], data)
        problem = _check_format(fields)
        if problem is not None:
            errors.append(ContentError(document.path, "format", problem))
            continue
        try:
            content = KINDS[document.kind].model_validate_json(
                json.dumps(fields), strict=True
            )
        except ValidationError as error:
            errors.extend(
                ContentError(document.path, field, reason)
                for field, reason in validation_problems(error)
            )
            continue
        content_id: str = content.id
        stem = PurePath(document.path).stem
        if stem != content_id:
            reason = f'file name "{stem}" does not match id "{content_id}"'
            errors.append(ContentError(document.path, "id", reason))
        elif (document.kind, content_id) in paths:
            first = paths[(document.kind, content_id)]
            reason = f'id "{content_id}" is already defined in {first}'
            errors.append(ContentError(document.path, "id", reason))
        else:
            loaded[document.kind][content_id] = content
            paths[(document.kind, content_id)] = document.path
    catalog = Catalog(
        elements=cast(dict[str, ElementDef], loaded["elements"]),
        resources=cast(dict[str, ResourceDef], loaded["resources"]),
        statuses=cast(dict[str, StatusDef], loaded["statuses"]),
        passives=cast(dict[str, PassiveDef], loaded["passives"]),
        skills=cast(dict[str, SkillDef], loaded["skills"]),
        zones=cast(dict[str, ZoneDef], loaded["zones"]),
        units=cast(dict[str, UnitDef], loaded["units"]),
        scenarios=cast(dict[str, ScenarioDef], loaded["scenarios"]),
        paths=paths,
    )
    errors.extend(check_catalog(catalog))
    return catalog, tuple(errors)


def build_catalog(documents: Sequence[Document]) -> Catalog:
    """Validates documents and gathers them in a catalog.

    The checks are those of `check_documents`; any error makes the whole load
    fail.

    Args:
        documents: Documents to load. Contents appear in the catalog in this
            order.

    Returns:
        The catalog.

    Raises:
        ContentErrors: If any document has a problem, or any content names
            something that does not exist or uses it where it cannot be.
    """
    catalog, errors = check_documents(documents)
    if errors:
        raise ContentErrors(errors)
    return catalog


def load_catalog(roots: Sequence[Path] = DEFAULT_ROOTS) -> Catalog:
    """Reads the content files under some roots into a catalog.

    Args:
        roots: Folders to read from, the later ones after the earlier ones.

    Returns:
        The catalog.

    Raises:
        ContentErrors: With every problem found, in files that cannot be
            parsed as well as in contents that do not validate.
    """
    documents, errors = read_documents(roots)
    try:
        catalog = build_catalog(documents)
    except ContentErrors as raised:
        raise ContentErrors((*errors, *raised.errors)) from None
    if errors:
        raise ContentErrors(tuple(errors))
    return catalog
