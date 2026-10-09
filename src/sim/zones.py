"""Zones: effects attached to a cell of the board, such as fire or mud.

A ZoneDef describes a kind of zone as data: the effects on units that enter
its cell or start their turn on it and how much entering costs. A Zone is one
instance of it on a cell; its duration is chosen by whoever creates it, a skill
or a scenario, not by the definition.

Zone durations count the turns of every unit, not of a bearer: at the start of
each turn every zone with a limit loses one turn.
"""

from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.skills import EffectDef, check_turns


@dataclass(frozen=True, kw_only=True)
class ZoneDef:
    """Definition of a kind of zone.

    The effects are applied as indirect, with the zone's source as actor and
    the unit on the cell as target.

    Attributes:
        id: Unique identifier, used to reference the zone from scenarios.
        name: Display name.
        description: Free text for whoever reads or edits the zone; the
            rules ignore it.
        on_enter: Effects applied, in order, to a unit entering the cell.
        on_stay: Effects applied, in order, to a unit starting its turn on
            the cell.
        move_cost: Movement points needed to enter the cell.

    Raises:
        ValueError: If move_cost is less than 1.
    """

    id: str
    name: str
    description: str = ""
    on_enter: tuple[EffectDef, ...] = ()
    on_stay: tuple[EffectDef, ...] = ()
    move_cost: int = 1

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.move_cost < 1:
            raise ValueError(f"move_cost must be >= 1, got {self.move_cost}")

    def new_zone(self, source_id: str | None, turns: int | None) -> Zone:
        """Create a fresh instance of this zone.

        Args:
            source_id: ID of the unit that created it; None for a zone without
                a source, such as one placed by a scenario.
            turns: How many turn starts, of any unit, it lasts; None for no
                limit.

        Returns:
            A zone with all its turns remaining.

        Raises:
            ValueError: If turns is less than 1.
        """
        check_turns(turns)
        return Zone(definition=self, source_id=source_id, remaining_turns=turns)


@dataclass(frozen=True, kw_only=True)
class Zone:
    """One zone on a cell.

    Immutable: a change, such as one turn less, replaces the instance.

    Attributes:
        definition: What the zone does.
        source_id: ID of the unit that created it, used as the actor of its
            effects even after that unit is knocked out; None for a zone
            without a source.
        remaining_turns: Turn starts left before it ends; None if it has no
            turn limit.
    """

    definition: ZoneDef
    source_id: str | None
    remaining_turns: int | None


@dataclass(frozen=True, kw_only=True)
class ZonePlacement:
    """A zone on a cell at the start of a battle, without a source.

    Attributes:
        position: The cell of the zone.
        zone_id: ID of a zone in the zone catalog.
        turns: How many turn starts, of any unit, the zone lasts; None for no
            limit, as for the terrain of a map.

    Raises:
        ValueError: If turns is less than 1.
    """

    position: BoardPosition
    zone_id: str
    turns: int | None = None

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        check_turns(self.turns)
