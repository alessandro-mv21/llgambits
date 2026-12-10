"""Battle setup and execution: building the state, running commands and effects."""

from collections import deque
from collections.abc import Iterator, Mapping, Sequence

from src.sim.board import Board, BoardPosition
from src.sim.commands import Command
from src.sim.config import DEFAULT_SEED
from src.sim.controller import Controller
from src.sim.dice import Dice
from src.sim.effects import Effect, EndTurnEffect, StartBattleEffect, StartTurnEffect
from src.sim.events import BattleEndedEvent, Event
from src.sim.skills import (
    ApplyStatusDef,
    CellEffectDef,
    CreateZoneDef,
    DamageDef,
    EffectDef,
    RemoveStatusDef,
    SkillDef,
)
from src.sim.state import BattleOutcome, BattleState, TurnState
from src.sim.statuses import StatusDef
from src.sim.timeline import next_unit_id, turn_delay
from src.sim.unit import BattleUnit, Team
from src.sim.zones import Zone, ZoneDef, ZonePlacement

MAX_EFFECTS_PER_COMMAND = 1000
"""Most effects one command may apply; exceeding it signals effects triggering each other in a loop."""


def _skill_catalog(
    skills: list[SkillDef], units: list[BattleUnit]
) -> dict[str, SkillDef]:
    """Index skills by ID and check that every unit's skills are among them.

    Args:
        skills: The skill definitions of the battle.
        units: The units of the battle.

    Returns:
        The skills by ID.

    Raises:
        ValueError: If two skills share an ID or a unit has a skill that is
            not in the list.
    """
    catalog = {skill.id: skill for skill in skills}
    if len(catalog) != len(skills):
        raise ValueError("Skill IDs must be unique.")
    for unit in units:
        for skill_id in unit.skill_ids:
            if skill_id not in catalog:
                raise ValueError(f"Unit {unit.id} has unknown skill {skill_id}.")
    return catalog


def _status_catalog(
    statuses: list[StatusDef],
    skills: dict[str, SkillDef],
    zone_defs: list[ZoneDef],
    units: list[BattleUnit],
) -> dict[str, StatusDef]:
    """Index statuses by ID and check that every status the effects name is among them.

    The effects checked are those of the skills, the periodic effects of the
    statuses, the effects of the zones and those of the reactions of the
    units' passives; they name a status when they apply or remove one.

    Args:
        statuses: The status definitions of the battle.
        skills: The skills of the battle, by ID.
        zone_defs: The zone definitions of the battle.
        units: The units of the battle, with their passives.

    Returns:
        The statuses by ID.

    Raises:
        ValueError: If two statuses share an ID or an effect of a skill,
            status, zone or passive names a status that is not in the list.
    """
    catalog = {status.id: status for status in statuses}
    if len(catalog) != len(statuses):
        raise ValueError("Status IDs must be unique.")
    owners = [(f"Skill {skill.id}", skill.effect_defs) for skill in skills.values()]
    owners += [(f"Status {status.id}", status.periodic) for status in statuses]
    owners += [(f"Zone {zone.id}", zone.on_enter + zone.on_stay) for zone in zone_defs]
    owners += [
        (f"Passive {passive.id}", passive.effect_defs)
        for unit in units
        for passive in unit.passives
    ]
    for owner, effects in owners:
        for effect in effects:
            if (
                isinstance(effect, ApplyStatusDef | RemoveStatusDef)
                and effect.status_id not in catalog
            ):
                raise ValueError(f"{owner} names unknown status {effect.status_id}.")
    return catalog


def needs_source(effect: EffectDef, statuses: Mapping[str, StatusDef]) -> bool:
    """Tell whether an effect can only be applied with a source unit.

    A DamageDef reads the source's ATTACK; applying a status passes the
    source on to the status, whose periodic effects may need it in turn.

    Args:
        effect: The effect definition.
        statuses: The status catalog, by ID; it must contain every status the
            effect applies, directly or through other statuses.

    Returns:
        True for a DamageDef, and for an ApplyStatusDef of a status with a
        periodic effect that needs a source.
    """
    match effect:
        case DamageDef():
            return True
        case ApplyStatusDef(status_id=status_id):
            # a status that applies itself must not loop forever
            seen = {status_id}
            pending = [status_id]
            while pending:
                for periodic in statuses[pending.pop()].periodic:
                    if isinstance(periodic, DamageDef):
                        return True
                    if (
                        isinstance(periodic, ApplyStatusDef)
                        and periodic.status_id not in seen
                    ):
                        seen.add(periodic.status_id)
                        pending.append(periodic.status_id)
            return False
        case _:
            return False


def _zone_catalog(
    zone_defs: list[ZoneDef],
    skills: Mapping[str, SkillDef],
    statuses: Mapping[str, StatusDef],
) -> dict[str, ZoneDef]:
    """Index zones by ID and check the cell effects that create them.

    Cell effects (see CellEffectDef) are allowed only in skills, which have
    an area to act on; a zone created from a status or a zone could also
    trigger itself without end.

    Args:
        zone_defs: The zone definitions of the battle.
        skills: The skills of the battle, by ID.
        statuses: The statuses of the battle, by ID.

    Returns:
        The zones by ID.

    Raises:
        ValueError: If two zones share an ID, a skill creates a zone that is
            not in the list, or a status or zone has a cell effect.
    """
    catalog = {zone.id: zone for zone in zone_defs}
    if len(catalog) != len(zone_defs):
        raise ValueError("Zone IDs must be unique.")
    for skill in skills.values():
        for effect in skill.effect_defs:
            if isinstance(effect, CreateZoneDef) and effect.zone_id not in catalog:
                raise ValueError(
                    f"Skill {skill.id} creates unknown zone {effect.zone_id}."
                )
    owners = [(f"Status {status.id}", status.periodic) for status in statuses.values()]
    owners += [(f"Zone {zone.id}", zone.on_enter + zone.on_stay) for zone in zone_defs]
    for owner, effects in owners:
        if any(isinstance(effect, CellEffectDef) for effect in effects):
            raise ValueError(f"{owner} has a cell effect: only skills can have one.")
    return catalog


def _initial_zones(
    board: Board,
    placements: Sequence[ZonePlacement],
    zone_defs: Mapping[str, ZoneDef],
    statuses: Mapping[str, StatusDef],
) -> dict[BoardPosition, Zone]:
    """Create the zones a battle starts with, all without a source.

    Args:
        board: The grid of the battle.
        placements: The zones and their cells.
        zone_defs: The zone catalog, by ID.
        statuses: The status catalog, by ID.

    Returns:
        A fresh zone on each cell, without a source.

    Raises:
        ValueError: If a cell is outside the board, an obstacle or the cell
            of an earlier placement, a zone is not in the catalog, or a zone
            has an effect that needs a source (see needs_source).
    """
    zones: dict[BoardPosition, Zone] = {}
    for placement in placements:
        cell, zone_id = placement.position, placement.zone_id
        where = f"({cell.x}, {cell.y})"
        if cell in zones:
            raise ValueError(f"Zone {zone_id} at {where} is on another zone.")
        if not board.in_bounds(cell):
            raise ValueError(f"Zone {zone_id} at {where} is outside the board.")
        if board.is_blocked(cell):
            raise ValueError(f"Zone {zone_id} at {where} is on an obstacle.")
        if zone_id not in zone_defs:
            raise ValueError(f"Unknown zone {zone_id} at {where}.")
        definition = zone_defs[zone_id]
        for effect in definition.on_enter + definition.on_stay:
            if needs_source(effect, statuses):
                raise ValueError(
                    f"Zone {zone_id} at {where} has no source, but one of its "
                    "effects needs one."
                )
        zones[cell] = definition.new_zone(source_id=None, turns=placement.turns)
    return zones


def begin_battle(state: BattleState) -> list[Event]:
    """Start the first turn of a battle built with new_battle_state.

    Call it once, before the first command. The reactions of the units to
    the start of the battle fire first; then the first unit's turn starts
    like any other, so its statuses act and count down.

    Args:
        state: The battle state to modify in place.

    Returns:
        The events of the battle start, of the first turn's start and of
        their consequences.
    """
    events = apply_effects(
        state,
        [StartBattleEffect(), StartTurnEffect(unit_id=state.turn_state.unit_id)],
    )
    events.extend(resolve_consequences(state))
    return events


def new_battle_state(
    board: Board,
    units: list[BattleUnit],
    skills: list[SkillDef] | None = None,
    statuses: list[StatusDef] | None = None,
    zone_defs: list[ZoneDef] | None = None,
    zones: Sequence[ZonePlacement] = (),
    seed: int = DEFAULT_SEED,
) -> BattleState:
    """Build the initial state of a battle.

    Every unit is scheduled as if it had just ended a turn at tick 0, so the
    first turn goes to the fastest unit.

    Args:
        board: The grid of the battle.
        units: The units taking part; the state keeps these same objects.
        skills: The skill catalog of the battle.
        statuses: The status catalog of the battle.
        zone_defs: The zone catalog of the battle.
        zones: The zones on the board at the start, without a source.
        seed: Seed of the battle's random draws; see Dice.

    Returns:
        The state at the start of the first turn.

    Raises:
        ValueError: If units is empty, a team is already defeated (see
            is_team_defeated), two skills or two statuses share an ID, a unit
            has a skill that is not in the catalog, an effect names a status
            that is not in the catalog, a zone is rejected by _zone_catalog,
            or a starting zone is rejected by _initial_zones.
    """
    skill_catalog = _skill_catalog(skills or [], units)
    status_catalog = _status_catalog(
        statuses or [], skill_catalog, zone_defs or [], units
    )
    zone_catalog = _zone_catalog(zone_defs or [], skill_catalog, status_catalog)
    units_by_id = {unit.id: unit for unit in units}
    next_turn_time = {unit.id: turn_delay(unit) for unit in units}
    state = BattleState(
        board=board,
        units=units_by_id,
        next_turn_time=next_turn_time,
        turn_state=TurnState(unit_id=next_unit_id(units_by_id, next_turn_time)),
        skills=skill_catalog,
        statuses=status_catalog,
        zone_defs=zone_catalog,
        zones=_initial_zones(board, zones, zone_catalog, status_catalog),
        dice=Dice(seed),
    )
    for team in Team:
        if is_team_defeated(state, team):
            raise ValueError(f"Team {team} is defeated before the battle starts.")
    return state


def is_team_defeated(state: BattleState, team: Team) -> bool:
    """Check whether a team is defeated.

    A team with bosses is defeated once all its bosses are knocked out; a team
    without bosses once all its units are.

    Args:
        state: The battle state.
        team: The team to check.

    Returns:
        True if the team is defeated.
    """
    leader_ids = state.bosses_for_team(team) or {
        unit.id for unit in state.units.values() if unit.team == team
    }
    return not any(state.unit(unit_id).is_alive for unit_id in leader_ids)


def resolve_consequences(state: BattleState) -> list[Event]:
    """Apply the consequences of a completed chain of effects.

    Repeated, after all the effects of a command, until neither applies:

    1. If at most one team is left undefeated, the battle ends: that team
       wins, or it is a draw if none is left. The turn does not change.
    2. Otherwise, if the unit whose turn it is has been knocked out or has
       ended its turn (turn_state.is_ending), its turn ends and the next
       unit's turn starts. That start can knock out the next unit too, for
       example through a periodic effect, so both checks run again.

    Args:
        state: The battle state to modify in place.

    Returns:
        The events of every forced end of turn, followed by a
        BattleEndedEvent if the battle ended; empty if nothing applied.
    """
    events: list[Event] = []
    teams = dict.fromkeys(unit.team for unit in state.units.values())
    while True:
        standing = [team for team in teams if not is_team_defeated(state, team)]
        if len(standing) <= 1:
            winner = standing[0] if standing else None
            state.outcome = BattleOutcome(winner=winner)
            events.append(BattleEndedEvent(winner=winner))
            return events
        current_id = state.turn_state.unit_id
        if state.unit(current_id).is_alive and not state.turn_state.is_ending:
            return events
        events.extend(apply_effects(state, [EndTurnEffect(unit_id=current_id)]))


def execute_command(state: BattleState, command: Command) -> list[Event]:
    """Validate a command, then apply the effects it resolves into.

    Once the effects are applied, resolve_consequences checks whether the
    battle has ended or the current unit has to lose its turn.

    Args:
        state: The battle state to modify in place.
        command: The command to execute.

    Returns:
        The events emitted by the effects, in order, followed by those of
        their consequences.

    Raises:
        IllegalCommandError: If the battle is over or the command is illegal;
            the state is unchanged.
    """
    command.validate(state)
    events = apply_effects(state, command.resolve(state))
    events.extend(resolve_consequences(state))
    return events


def apply_effects(state: BattleState, effects: list[Effect]) -> list[Event]:
    """Apply effects depth-first.

    The children of an effect are applied right after it, before its
    siblings, in the order they were returned.

    Args:
        state: The battle state to modify in place.
        effects: The effects to apply, in order.

    Returns:
        The events emitted by every applied effect, in order.

    Raises:
        RuntimeError: If more than MAX_EFFECTS_PER_COMMAND effects are applied;
            the effects applied so far are not undone.
    """
    events: list[Event] = []
    queue = deque(effects)
    applied = 0
    while queue:
        applied += 1
        if applied > MAX_EFFECTS_PER_COMMAND:
            raise RuntimeError(
                f"More than {MAX_EFFECTS_PER_COMMAND} effects in one command: "
                "effects are probably triggering each other in a loop."
            )
        children, emitted_events = queue.popleft().apply(state)
        events.extend(emitted_events)
        # extendleft inserts one at a time, so reversing keeps the children's order
        queue.extendleft(reversed(children))
    return events


class Battle:
    """A battle driven by controllers, one command at a time.

    Attributes:
        state: The battle state, modified as the battle runs.
        controllers: The controller choosing the commands of each unit, by unit ID.
        started: Whether the first turn has started.
    """

    state: BattleState
    controllers: dict[str, Controller]
    started: bool

    def __init__(
        self,
        board: Board,
        units: list[BattleUnit],
        controllers: dict[str, Controller],
        skills: list[SkillDef] | None = None,
        statuses: list[StatusDef] | None = None,
    ):
        """Build the initial state of the battle.

        Args:
            board: The grid of the battle.
            units: The units taking part.
            controllers: The controller of each unit, by unit ID.
            skills: The skill catalog of the battle.
            statuses: The status catalog of the battle.

        Raises:
            ValueError: If units is empty, a team is already defeated, two
                skills or two statuses share an ID, a unit has a skill that
                is not in the catalog, or an effect names an unknown status.
        """
        self.state = new_battle_state(board, units, skills, statuses)
        self.controllers = controllers
        self.started = False

    def run(self) -> Iterator[list[Event]]:
        """Run the battle until it has an outcome.

        The battle advances only while the caller iterates. The first
        iteration of the first run starts the first turn; each following one
        asks the current unit's controller for a command and executes it.

        Yields:
            The events of the first turn's start, then those of each executed
            command.
        """
        if not self.started:
            self.started = True
            yield begin_battle(self.state)
        while not self.state.is_over:
            yield self.step()

    def step(self) -> list[Event]:
        """Ask the current unit's controller for a command and execute it.

        Returns:
            The events of the executed command.

        Raises:
            ValueError: If the current unit has no controller.
            IllegalCommandError: If the controller returns an illegal command.
        """
        current_unit_id = self.state.turn_state.unit_id
        controller = self.controllers.get(current_unit_id)
        if controller is None:
            raise ValueError(f"No controller for unit {current_unit_id}")
        command = controller.decide(self.state, current_unit_id)
        return execute_command(self.state, command)
