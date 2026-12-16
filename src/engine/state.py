"""State of a battle: everything that changes while it is fought.

The state is made of instances. An instance points at its definition by id
(`UnitState` holds skill ids, `StatusInstance` the id of a status) and holds
only what changes: hit points, turns left, positions. Definitions are never
modified, so `copy.deepcopy(state)` copies the instances and shares the
definitions: the catalog, the scenario, the frozen base statistics, the grid
and the events of the log. Everything else, dice included, is copied.

Lists and dictionaries taken from a definition are copied into the state, so
changing the skills of a unit in the state leaves the definition alone.
"""

from dataclasses import dataclass, field

from src.engine.catalog import Catalog
from src.engine.defs.base import Cell, Direction, Facing, Result, Team, UnitStatus
from src.engine.defs.effects import DamageEffect
from src.engine.defs.scenario import ScenarioDef
from src.engine.defs.stats import Stats
from src.engine.dice import Dice
from src.engine.events import Event, EventKind, HitSnapshot
from src.engine.space import Grid


@dataclass
class ResourceValue:
    """Amount a unit has of a resource.

    Attributes:
        value: How much it has now.
        max: Most it can have.
        per_turn: How much it gets back at the start of each of its turns.
    """

    value: int
    max: int
    per_turn: int


@dataclass
class StatusInstance:
    """A status on a unit.

    Attributes:
        status: Id of the status.
        source: Id of the unit that applied it last, if any.
        turns: Turns left; None for a status that stays.
        charges: Charges left; None for a status without charges.
        number: Number of the instance, from `BattleState.new_number`.
        born: Value of `BattleState.applied` when the status was created.
    """

    status: str
    source: str | None
    turns: int | None
    charges: int | None
    number: int
    born: int


@dataclass
class UnitState:
    """A unit in the battle.

    Attributes:
        id: Id of the unit in the scenario.
        name: Name shown to people.
        team: Side it fights for.
        boss: Whether it is a boss.
        order: Place in the order of the units: its place in the scenario,
            with the reserve after the units of the scenario.
        stats: Base statistics, before any modifier.
        skills: Ids of its skills. A list of its own, which the direction of
            the battle can change.
        passives: Ids of its passives.
        unit_state: Whether it is on the field, KO, exited or in the reserve.
        position: Cell it stands on; None off the field and in a battle
            without a grid.
        facing: Way it is turned; None in a battle without a grid and for a
            unit of the reserve that has none.
        hp: Hit points it has now.
        resources: Its resources, by id.
        statuses: Its statuses in the order they were applied, which applying
            one again does not change.
        turns: Turns it has started.
        born: Value of `BattleState.applied` when the unit was created.
    """

    id: str
    name: str
    team: Team
    boss: bool
    order: int
    stats: Stats
    skills: list[str]
    passives: tuple[str, ...]
    unit_state: UnitStatus
    position: Cell | None
    facing: Facing | None
    hp: int
    resources: dict[str, ResourceValue]
    statuses: list[StatusInstance] = field(default_factory=list)
    turns: int = 0
    born: int = 0

    @property
    def on_field(self) -> bool:
        """Whether the unit is on the field, as opposed to KO, exited or in the
        reserve."""
        return self.unit_state is UnitStatus.ON_FIELD

    @property
    def fighting(self) -> bool:
        """Whether the unit is on the field with some hit points left."""
        return self.on_field and self.hp > 0


@dataclass
class ZoneInstance:
    """A zone on a cell.

    Attributes:
        zone: Id of the zone.
        cell: Cell it lies on.
        source: Id of the unit that created it; None for a zone of the board.
        turns: Turns left; None for a zone that stays.
        number: Number of the instance, from `BattleState.new_number`.
        born: Value of `BattleState.applied` when the zone was created.
    """

    zone: str
    cell: Cell
    source: str | None
    turns: int | None
    number: int
    born: int


@dataclass
class ChargeEntry:
    """A skill being charged, waiting on the timeline.

    Attributes:
        number: Number of the entry, from `BattleState.new_number`; it orders
            the entries by creation.
        unit: Id of the unit that charges the skill.
        skill: Id of the skill.
        aim: Cell it is aimed at; None when aimed at a unit or at nothing.
        target: Id of the unit it is aimed at, in a battle without a grid.
        speed: Speed the charge advances at, fixed when it starts.
        readiness: Readiness of the entry.
        from_reaction: Whether a reaction started the charge, so that the
            skill is still a reaction's when it resolves.
    """

    number: int
    unit: str
    skill: str
    aim: Cell | None
    target: str | None
    speed: int
    readiness: int
    from_reaction: bool = False


@dataclass
class Timeline:
    """Who acts next.

    Attributes:
        readiness: Readiness of the turn of each unit on the timeline, by id.
        charges: Skills being charged, in the order they were started.
        extra: Ids of the units that have an extra turn waiting, in the order
            the turns were granted.
    """

    readiness: dict[str, int] = field(default_factory=dict)
    charges: list[ChargeEntry] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)


@dataclass
class Turn:
    """The turn being played.

    Attributes:
        number: Number of the turn, counted over the battle.
        unit: Id of the unit playing it.
        extra: Whether it is an extra turn.
        moved: Whether the unit has used its move.
        acted: Whether the unit has used its action.
        skipped: Whether the turn is skipped, so that it takes no commands.
        knocked_out: Whether the unit playing it has been knocked out during
            it, even if it has been revived since: the rest of the turn is
            lost.
        commands: Commands given so far.
    """

    number: int
    unit: str
    extra: bool
    moved: bool = False
    acted: bool = False
    skipped: bool = False
    knocked_out: bool = False
    commands: int = 0


@dataclass
class Hit:
    """A hit in progress, from its defensive roll to its conclusion.

    Attributes:
        number: Number of the hit, from `BattleState.new_number`.
        source: Id of the unit that makes the hit.
        target: Id of the unit that receives it.
        skill: Id of the skill that made it.
        effect: The damage to do.
        tags: Labels of the hit.
        direction: Where the hit comes from, relative to the target.
        dodge: Roll for the dodge, from 0 to 99.
        roll: Roll for the variation of the damage, as a percentage.
        crit: Roll for the critical hit, from 0 to 99.
        critical: Whether the hit is critical.
        reductions: Percentages by which reactions reduce the hit.
        canceled: Whether a reaction canceled the hit.
        crit_chance: The `crit_chance` of the source read for the critical
            roll; `None` until it has been read.
        dodge_chance: The `dodge_chance` of the target read for the dodge
            roll; `None` until it has been read.
    """

    number: int
    source: str
    target: str
    skill: str
    effect: DamageEffect
    tags: tuple[str, ...]
    direction: Direction
    dodge: int
    roll: int
    crit: int
    critical: bool
    reductions: list[int]
    canceled: bool = False
    crit_chance: int | None = None
    dodge_chance: int | None = None

    def snapshot(self) -> HitSnapshot:
        """Copies what events say about the hit.

        Returns:
            The snapshot, which later changes to the hit do not reach.
        """
        return HitSnapshot(
            id=self.number,
            source=self.source,
            target=self.target,
            skill=self.skill,
            tags=self.tags,
            direction=self.direction,
            critical=self.critical,
            element=self.effect.element,
            crit_chance=self.crit_chance,
            dodge_chance=self.dodge_chance,
        )


@dataclass(frozen=True)
class Outcome:
    """How a battle ended.

    Attributes:
        result: Result, from the point of view of the player.
        reason: Why the battle ended: `objective`, `no_one_can_act`,
            `turn_limit`, `effect_cap` or `command_cap`.
        turns: Turns started in the battle.
        objectives: Ids of the objectives that held, for the reason
            `objective`; with objectives of different results at the same
            check the result is a draw.
    """

    result: Result
    reason: str
    turns: int
    objectives: tuple[str, ...] = ()

    def to_event(self) -> Event:
        """Builds the event that tells the battle is over.

        Returns:
            A `battle_ended` event with the result, the reason and the ids of
            the objectives as a list of its own.
        """
        return Event(
            EventKind.BATTLE_ENDED,
            data={
                "result": self.result,
                "reason": self.reason,
                "objectives": list(self.objectives),
            },
        )


@dataclass
class BattleState:
    """Everything that changes in a battle.

    Attributes:
        catalog: Definitions the battle uses, shared by copies.
        scenario: Scenario the battle started from, shared by copies.
        grid: The grid; None in a battle without one, shared by copies.
        dice: Random numbers of the battle.
        units: Every unit by id: those of the scenario in its order, then the
            reserve.
        zones: Zones by cell.
        timeline: Turns and charges waiting.
        turn: The turn being played, if any.
        hits: Hits in progress, by number.
        variables: Numbers of the battle, by name.
        objectives: Whether each objective is active, by id.
        fired_this_turn: Ids of the reaction instances that have fired during
            this turn; only for membership, never to produce an order.
        fired_this_battle: Ids of those that have fired during the battle,
            likewise.
        battle_turns: Turns started in the battle.
        counter: Last number given by `new_number`.
        applied: Effects applied so far; a bearer with `born` equal to it
            does not hear the events of the effect applying now.
        outcome: How the battle ended, once it has.
        log: Events in the order they happened.
        overflows: Names of the calculations that went beyond 64 bits since the
            effect being applied began, one for each time `note_overflow`
            noted one (so a name can repeat). The battle empties it before
            each effect and turns it into `numeric_overflow` events after.
        fallen_statuses: The statuses a unit had just before the effect being
            applied knocked it out, by unit id; empty if it knocked out no one.
            The battle empties it before each effect. The unit loses them in the
            same effect, but they still answer its `knocked_out`.
    """

    catalog: Catalog
    scenario: ScenarioDef
    grid: Grid | None
    dice: Dice
    units: dict[str, UnitState] = field(default_factory=dict)
    zones: dict[Cell, ZoneInstance] = field(default_factory=dict)
    timeline: Timeline = field(default_factory=Timeline)
    turn: Turn | None = None
    hits: dict[int, Hit] = field(default_factory=dict)
    variables: dict[str, int] = field(default_factory=dict)
    objectives: dict[str, bool] = field(default_factory=dict)
    fired_this_turn: set[str] = field(default_factory=set)
    fired_this_battle: set[str] = field(default_factory=set)
    battle_turns: int = 0
    counter: int = 0
    applied: int = 0
    outcome: Outcome | None = None
    log: list[Event] = field(default_factory=list)
    overflows: list[str] = field(default_factory=list)
    fallen_statuses: dict[str, list[StatusInstance]] = field(default_factory=dict)

    def unit(self, unit_id: str) -> UnitState:
        """Finds a unit.

        Args:
            unit_id: Id of the unit.

        Returns:
            The unit.

        Raises:
            KeyError: If there is no such unit.
        """
        return self.units[unit_id]

    def new_number(self) -> int:
        """Gives the number of a new instance of a status, zone, hit or charge.

        One counter serves all of them, so numbers are never repeated and
        order the instances by creation.

        Returns:
            The next number; the first one is 1.
        """
        self.counter += 1
        return self.counter

    def fighting_units(self) -> list[UnitState]:
        """Lists the units that are on the field with hit points left.

        Returns:
            The units in the order of `units`.
        """
        return [unit for unit in self.units.values() if unit.fighting]
