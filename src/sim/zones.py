"""Zones: effects attached to a cell of the board, such as fire or mud.

A ZoneDef describes a kind of zone as data: the effects on units that enter
its cell or start their turn on it, how long it lasts and how much entering
costs. A Zone is one instance of it on a cell.

Zone durations count the turns of every unit, not of a bearer: at the start of
each turn every zone with a limit loses one turn.
"""

from dataclasses import dataclass

from src.sim.skills import EffectDef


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
        turns: How many turn starts, of any unit, the zone lasts; None for no
            limit. With 1 it ends at the start of the next turn.
        move_cost: Movement points needed to enter the cell.

    Raises:
        ValueError: If turns is less than 1 or move_cost is less than 1.
    """

    id: str
    name: str
    description: str = ""
    on_enter: tuple[EffectDef, ...] = ()
    on_stay: tuple[EffectDef, ...] = ()
    turns: int | None = None
    move_cost: int = 1

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.turns is not None and self.turns < 1:
            raise ValueError(f"turns must be >= 1 or None, got {self.turns}")
        if self.move_cost < 1:
            raise ValueError(f"move_cost must be >= 1, got {self.move_cost}")

    def new_zone(self, source_id: str | None) -> Zone:
        """Create a fresh instance of this zone.

        Args:
            source_id: ID of the unit that created it; None for a zone without
                a source, such as one placed by a scenario.

        Returns:
            A zone with all its turns remaining.
        """
        return Zone(definition=self, source_id=source_id, remaining_turns=self.turns)


@dataclass(frozen=True, kw_only=True)
class Zone:
    """One zone on a cell.

    Immutable: a change, such as one turn less, replaces the instance.

    Attributes:
        definition: What the zone does.
        source_id: ID of the unit that created it, used as the actor of its
            effects even after that unit is knocked out; None for a zone
            without a source.
        remaining_turns: Turn starts left before it ends; None if the
            definition has no turn limit.
    """

    definition: ZoneDef
    source_id: str | None
    remaining_turns: int | None
