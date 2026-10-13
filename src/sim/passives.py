"""Passives: permanent traits of a unit, such as a Picto of Expedition 33.

A PassiveDef describes a passive as data. A scenario assigns passives to a
unit, which keeps them for the whole battle: unlike a status, a passive has
no duration, is never consumed or removed and is kept when the unit is
knocked out.
"""

from dataclasses import dataclass

from src.sim.modifiers import StatModifier


@dataclass(frozen=True, kw_only=True)
class PassiveDef:
    """Definition of a passive.

    Attributes:
        id: Unique identifier, used to reference the passive from scenarios.
        name: Display name.
        description: Free text for whoever reads or edits the passive; the
            rules ignore it.
        modifiers: Stat modifiers always active on the unit; they combine with
            those of the unit's statuses.
    """

    id: str
    name: str
    description: str = ""
    modifiers: tuple[StatModifier, ...] = ()
