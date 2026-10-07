"""Damage elements and the statistics that resist them.

Every damage effect has an element. Physical damage is reduced by DEFENCE,
subtracted from direct hits; every other element by the target's resistance
to it, a percentage of the damage removed.
"""

from enum import StrEnum

from src.sim.modifiers import Stat


class Element(StrEnum):
    """The kind of damage an effect deals, which decides how it is reduced."""

    PHYSICAL = "physical"
    """Reduced by DEFENCE on direct hits; no resistance."""
    FIRE = "fire"
    ICE = "ice"
    LIGHTNING = "lightning"
    WIND = "wind"


RESISTANCES: dict[Element, Stat] = {
    Element.FIRE: Stat.FIRE_RESISTANCE,
    Element.ICE: Stat.ICE_RESISTANCE,
    Element.LIGHTNING: Stat.LIGHTNING_RESISTANCE,
    Element.WIND: Stat.WIND_RESISTANCE,
}
"""The resistance statistic of each element; PHYSICAL has none."""
