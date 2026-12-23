"""What a new content starts as, and the ids it gets.

A new content is the smallest definition of its kind that loads without
problems in a project, so the editor opens on something valid that the user
then shapes. `new_id` turns the name the user typed into the id of the file.
"""

import re
import unicodedata
from collections.abc import Collection

from src.engine.constants import FORMAT_VERSION

MAX_ID_LENGTH = 64
"""Most characters of an id the studio creates: it names a file, and file
systems refuse names of a few hundred."""

DEFAULT_ID = "content"
"""Id of a content whose name has nothing an id can keep."""

_NUMBER_ROOM = 8
"""Characters of an id kept free for the `_2`, `_3`... that makes it unique."""

COPY_SUFFIX = "_copy"
"""What a duplicate adds to the id of the content it copies."""

_BOARD = {"width": 5, "height": 4}
"""Grid of a new scenario: small, and enough to place its unit on."""

_STATS = {
    "max_hp": 100,
    "attack": 10,
    "defence": 5,
    "speed": 100,
    "movement_range": 2,
}
"""Base statistics of a new unit, with the movement a grid needs."""


def new_id(name: str, taken: Collection[str]) -> str:
    """Makes the id of a new content from the name the user gave it.

    The name is lowercased, accents are dropped and every run of characters
    other than letters and digits becomes one underscore, with none at the
    ends: "Fire Bolt!" gives `fire_bolt`. A name with nothing left gives
    `content`. A longer id is cut to leave room for the number. If the id is
    taken, `_2`, `_3`... is added until it is not.

    Args:
        name: The name of the content, as typed.
        taken: The ids of the same kind that already exist.

    Returns:
        An id of at most `MAX_ID_LENGTH` characters made of `[a-z0-9_]` that is
        not in `taken`.
    """
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "_", ascii_name.lower())
    base = base[: MAX_ID_LENGTH - _NUMBER_ROOM].strip("_") or DEFAULT_ID
    candidate, number = base, 2
    while candidate in taken:
        candidate = f"{base}_{number}"
        number += 1
    return candidate


def copy_id(content_id: str, taken: Collection[str]) -> str:
    """Makes the id of the duplicate of a content.

    It is the original's id plus `_copy`, and `_2`, `_3`... if that is taken.
    A long id is cut before the suffix is added, so that the copy still says
    what it is.

    Args:
        content_id: The id of the content that is copied.
        taken: The ids of the same kind that already exist.

    Returns:
        An id of at most `MAX_ID_LENGTH` characters, ending in `_copy` or in
        a number, that is not in `taken`.
    """
    room = MAX_ID_LENGTH - _NUMBER_ROOM - len(COPY_SUFFIX)
    return new_id(f"{content_id[:room].rstrip('_')}{COPY_SUFFIX}", taken)


def template(
    kind: str, content_id: str, name: str, unit_model: str | None = None
) -> dict[str, object]:
    """Gives the smallest definition of a kind that loads without problems.

    The definition is complete without anything else in the project: a skill
    does one damage and names no resource, a unit has its base statistics and
    no skills.

    Args:
        kind: A kind of content, a key of `KINDS`.
        content_id: Id of the new content.
        name: Its name.
        unit_model: Id of the unit model a new scenario places; None for a
            scenario whose one unit is written in full. Used only by
            scenarios.

    Returns:
        The data of the file, as `json.loads` would give it.

    Raises:
        KeyError: If `kind` is not a key of `KINDS`.
    """
    head: dict[str, object] = {"format": FORMAT_VERSION, "id": content_id, "name": name}
    match kind:
        case "elements" | "statuses" | "passives" | "zones":
            return head
        case "resources":
            return head | {"max": 10, "start": 0, "per_turn": 0}
        case "skills":
            effect = {"type": "damage", "power": 100}
            return head | {
                "max_distance": 1,
                "effects": [{"effect": effect, "sides": ["enemy"]}],
            }
        case "units":
            return head | {"stats": dict(_STATS)}
        case "scenarios":
            unit: dict[str, object] = {"id": "unit", "team": "player"}
            unit |= {"unit": unit_model} if unit_model else {"stats": dict(_STATS)}
            unit["position"] = [0, 0]
            return head | {"board": dict(_BOARD), "units": [unit]}
    raise KeyError(kind)
