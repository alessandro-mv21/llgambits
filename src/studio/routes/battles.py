"""Routes of the Play screen: battles played from the studio.

Every route of a battle takes `project`, the folder of the project the client
has open, as a query parameter, and is refused (409) when the server has
another one open. Every answer is the battle's `BattleView`: its state at the
cursor, who gives the next command and, when it is the user, what can be done.
The studio shows what these routes say and decides nothing: legality, reasons,
areas, recipients and directions all come from the engine.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel

from src.engine.commands import aims_for, legal_commands, recipients_for, skill_problem
from src.engine.content.sentences import catalog_namer, describe_objective, with_units
from src.engine.controller import CONTROLLERS
from src.engine.defs.base import Cell, Direction, Facing, Result, Team, UnitStatus
from src.engine.defs.commands import Command, EndTurnCommand, MoveCommand
from src.engine.defs.scenario import BoardDef
from src.engine.space import hit_direction
from src.engine.state import BattleState, UnitState
from src.engine.stats import stat
from src.engine.targeting import area_cells, split_aim
from src.engine.timeline import turn_order
from src.studio.battles import BattleSession, BattleSessions, Due
from src.studio.errors import StudioError
from src.studio.project import Project
from src.studio.routes.content import find_entry
from src.studio.routes.deps import CurrentProject, workspace
from src.studio.writes import require_open

router = APIRouter(tags=["battles"])

FORECAST_LENGTH = 12
"""How many entries of the timeline a battle view foresees."""


class Controllers(BaseModel):
    """The controller of each team: `manual` or the name of a registered one.

    Attributes:
        player: Controller of the player's team.
        opponent: Controller of the opponents.
    """

    player: str
    opponent: str


class NewBattle(BaseModel):
    """Body of the route that starts a battle.

    Attributes:
        scenario: Id of the scenario to fight.
        seed: Seed of the dice.
        controllers: Who plays each team.
    """

    scenario: str
    seed: int
    controllers: Controllers


class PlayCommand(BaseModel):
    """Body of the route that gives a command.

    Attributes:
        command: The command of the unit in turn, as a replay stores it.
    """

    command: Command


class GoTo(BaseModel):
    """Body of the route that moves the cursor.

    Attributes:
        index: Number of commands to have carried out, from 0 to the total.
    """

    index: int


class ResourceView(BaseModel):
    """What a unit has of a resource.

    Attributes:
        value: How much it has now.
        max: Most it can have.
    """

    value: int
    max: int


class StatusView(BaseModel):
    """A status on a unit.

    Attributes:
        status: Id of the status.
        name: Its name.
        turns: Turns left; None for a status that stays.
        charges: Charges left; None for a status without charges.
        source: Id of the unit that applied it, if any.
    """

    status: str
    name: str
    turns: int | None
    charges: int | None
    source: str | None


class Charging(BaseModel):
    """A skill a unit is charging.

    Attributes:
        skill: Id of the skill.
        name: Its name.
    """

    skill: str
    name: str


class UnitInBattle(BaseModel):
    """A unit of the battle.

    Attributes:
        id: Id of the unit in the scenario.
        name: Name shown to people.
        team: Side it fights for.
        model: Id of its unit model, None for a unit written in full.
        position: Cell it stands on; None off the field and without a grid.
        facing: Way it is turned; None without a grid.
        hp: Hit points it has.
        max_hp: Most hit points it can have now (modifiers included).
        status: Whether it is on the field, KO, exited or in the reserve.
        resources: Its resources, by id.
        statuses: Its statuses, in the order they were applied.
        charging: The skill it is charging, if any.
    """

    id: str
    name: str
    team: Team
    model: str | None
    position: Cell | None
    facing: Facing | None
    hp: int
    max_hp: int
    status: UnitStatus
    resources: dict[str, ResourceView]
    statuses: list[StatusView]
    charging: Charging | None


class ZoneView(BaseModel):
    """A zone on the board.

    Attributes:
        zone: Id of the zone.
        name: Its name.
        cell: Cell it lies on.
        turns: Turns left; None for a zone that stays.
        source: Id of the unit that created it; None for a zone of the board.
    """

    zone: str
    name: str
    cell: Cell
    turns: int | None
    source: str | None


class TurnView(BaseModel):
    """The turn being played.

    Attributes:
        unit: Id of the unit playing it.
        number: Number of the turn, counted over the battle.
        extra: Whether it is an extra turn.
        moved: Whether the unit has used its move.
        acted: Whether the unit has used its action.
    """

    unit: str
    number: int
    extra: bool
    moved: bool
    acted: bool


class ObjectiveView(BaseModel):
    """An objective of the scenario.

    Attributes:
        id: Id of the objective.
        text: What it asks, as a sentence.
        active: Whether it counts now.
    """

    id: str
    text: str
    active: bool


class OutcomeView(BaseModel):
    """How the battle ended.

    Attributes:
        result: Result from the point of view of the player.
        reason: Why the battle ended.
        turns: Turns started in the battle.
        objectives: Ids of the objectives that held.
    """

    result: Result
    reason: str
    turns: int
    objectives: list[str]


class StateView(BaseModel):
    """The state of the battle at the cursor.

    Attributes:
        board: The board of the scenario; None for a battle without a grid.
        units: Every unit, in the order of the scenario, the reserve last.
        zones: The zones on the board.
        turn: The turn being played; None when the battle is over.
        battle_turns: Turns started in the battle.
        turn_limit: Turns after which the battle ends in a draw.
        objectives: The objectives of the scenario.
        variables: The numbers of the battle, by name.
        outcome: How the battle ended; None while it goes on.
    """

    board: BoardDef | None
    units: list[UnitInBattle]
    zones: list[ZoneView]
    turn: TurnView | None
    battle_turns: int
    turn_limit: int
    objectives: list[ObjectiveView]
    variables: dict[str, int]
    outcome: OutcomeView | None


class ForecastEntry(BaseModel):
    """An entry of the timeline to come.

    Attributes:
        key: The unit's id, or `charge:<number>` for a skill being charged.
        unit: Id of the unit whose turn it is, or that charges the skill.
        charge_skill: Id of the skill being charged; None for a turn.
    """

    key: str
    unit: str
    charge_skill: str | None


class MoveOption(BaseModel):
    """A move the unit in turn can make.

    Attributes:
        path: Cells it steps on, without the one it starts from.
    """

    path: list[Cell]


class Recipient(BaseModel):
    """A unit that a skill aimed somewhere would act on.

    Attributes:
        unit: Id of the unit.
        direction: Where the hit comes from relative to its facing; None
            without a grid, or when it has no cell.
    """

    unit: str
    direction: Direction | None


class AimOption(BaseModel):
    """A place a skill can be aimed at.

    Attributes:
        aim: The cell, on a grid; None without one.
        target: The unit aimed at, without a grid; None on one.
        area: Cells the skill covers aimed there; empty without a grid.
        recipients: The units it would act on.
    """

    aim: Cell | None
    target: str | None
    area: list[Cell]
    recipients: list[Recipient]


class SkillOption(BaseModel):
    """A skill of the unit in turn.

    Attributes:
        skill: Id of the skill.
        name: Its name.
        problem: Why the unit cannot use it now; None when it can.
        aims: Where it can be aimed; empty when it has a problem.
    """

    skill: str
    name: str
    problem: str | None
    aims: list[AimOption]


class LegalCommands(BaseModel):
    """What the unit in turn can be told to do; empty when no user is due.

    Attributes:
        moves: Each cell it can reach, with its path.
        skills: Every skill it has, usable or not.
        end_turn: The facings it can end the turn with, the current one
            first; one `None` without a grid.
    """

    moves: list[MoveOption]
    skills: list[SkillOption]
    end_turn: list[Facing | None]


class BattleView(BaseModel):
    """A battle at its cursor.

    Attributes:
        id: Id of the session.
        scenario: Id of the scenario.
        seed: Seed of the dice.
        controllers: Who plays each team.
        cursor: Commands carried out.
        total: Commands of the history, those after the cursor included.
        due: Who gives the next command: the user, a controller or no one.
        state: The state of the battle.
        forecast: The entries of the timeline after the turn in progress,
            the next one first; empty when the battle is over.
        commands: What the user can do; empty unless `due` is `manual`.
    """

    id: str
    scenario: str
    seed: int
    controllers: Controllers
    cursor: int
    total: int
    due: Due
    state: StateView
    forecast: list[ForecastEntry]
    commands: LegalCommands


def checked_project(
    project: CurrentProject, requested: Annotated[str, Query(alias="project")]
) -> Project:
    """Gives the open project once the client has said it is the one it has open."""
    require_open(project, requested, "battles")
    return project


OpenProject = Annotated[Project, Depends(checked_project)]
"""The open project, for a request that says it is the one the client has open."""


def battle_sessions(project: OpenProject, request: Request) -> BattleSessions:
    """Gives the sessions of the open project."""
    return workspace(request).battles


Sessions = Annotated[BattleSessions, Depends(battle_sessions)]


def _unit_view(state: BattleState, unit: UnitState) -> UnitInBattle:
    catalog = state.catalog
    charge = next((c for c in state.timeline.charges if c.unit == unit.id), None)
    definition = next(
        (
            d
            for d in (*state.scenario.units, *state.scenario.reserve)
            if d.id == unit.id
        ),
        None,
    )
    return UnitInBattle(
        id=unit.id,
        name=unit.name,
        team=unit.team,
        model=definition.unit if definition else None,
        position=unit.position,
        facing=unit.facing,
        hp=unit.hp,
        max_hp=stat(state, unit.id, "max_hp"),
        status=unit.unit_state,
        resources={
            resource: ResourceView(value=held.value, max=held.max)
            for resource, held in unit.resources.items()
        },
        statuses=[
            StatusView(
                status=s.status,
                name=catalog.statuses[s.status].name,
                turns=s.turns,
                charges=s.charges,
                source=s.source,
            )
            for s in unit.statuses
        ],
        charging=None
        if charge is None
        else Charging(skill=charge.skill, name=catalog.skills[charge.skill].name),
    )


def _state_view(state: BattleState) -> StateView:
    scenario = state.scenario
    name = with_units(catalog_namer(state.catalog), scenario)
    objectives = {o.id: o for o in scenario.objectives}
    outcome = state.outcome
    turn = state.turn
    return StateView(
        board=scenario.board,
        units=[_unit_view(state, unit) for unit in state.units.values()],
        zones=[
            ZoneView(
                zone=z.zone,
                name=state.catalog.zones[z.zone].name,
                cell=z.cell,
                turns=z.turns,
                source=z.source,
            )
            for z in state.zones.values()
        ],
        turn=None
        if turn is None or outcome is not None
        else TurnView(
            unit=turn.unit,
            number=turn.number,
            extra=turn.extra,
            moved=turn.moved,
            acted=turn.acted,
        ),
        battle_turns=state.battle_turns,
        turn_limit=scenario.turn_limit,
        objectives=[
            ObjectiveView(
                id=objective_id,
                text=describe_objective(objectives[objective_id], name),
                active=active,
            )
            for objective_id, active in state.objectives.items()
        ],
        variables=dict(state.variables),
        outcome=None
        if outcome is None
        else OutcomeView(
            result=outcome.result,
            reason=outcome.reason,
            turns=outcome.turns,
            objectives=list(outcome.objectives),
        ),
    )


def _forecast(state: BattleState) -> list[ForecastEntry]:
    if state.outcome is not None:
        return []
    charges = {f"charge:{c.number}": c for c in state.timeline.charges}
    entries = []
    for key in turn_order(state, FORECAST_LENGTH):
        charge = charges.get(key)
        entries.append(
            ForecastEntry(
                key=key,
                unit=charge.unit if charge else key,
                charge_skill=charge.skill if charge else None,
            )
        )
    return entries


def _direction(state: BattleState, user: str, target: str) -> Direction | None:
    attacker = state.units[user].position
    unit = state.units[target]
    if state.grid is None or attacker is None:
        return None
    if unit.position is None or unit.facing is None:
        return None
    return hit_direction(attacker, unit.position, unit.facing)


def _aim_option(
    state: BattleState, user: str, skill: str, aim: Cell | str | None
) -> AimOption:
    cell, target = split_aim(aim)
    return AimOption(
        aim=cell,
        target=target,
        area=area_cells(state, skill, cell) if cell is not None else [],
        recipients=[
            Recipient(unit=unit, direction=_direction(state, user, unit))
            for unit in recipients_for(state, user, skill, aim)
        ],
    )


def _legal_commands(state: BattleState) -> LegalCommands:
    turn = state.turn
    if turn is None:
        return LegalCommands(moves=[], skills=[], end_turn=[])
    legal = legal_commands(state)
    skills = []
    for skill in state.units[turn.unit].skills:
        problem = skill_problem(state, turn.unit, skill)
        aims = [] if problem else aims_for(state, turn.unit, skill)
        skills.append(
            SkillOption(
                skill=skill,
                name=state.catalog.skills[skill].name,
                problem=problem,
                aims=[_aim_option(state, turn.unit, skill, aim) for aim in aims],
            )
        )
    return LegalCommands(
        moves=[MoveOption(path=c.path) for c in legal if isinstance(c, MoveCommand)],
        skills=skills,
        end_turn=[c.facing for c in legal if isinstance(c, EndTurnCommand)],
    )


def battle_view(session: BattleSession) -> BattleView:
    """Describes a battle at its cursor."""
    state = session.state
    controllers = session.controllers
    return BattleView(
        id=session.id,
        scenario=session.scenario,
        seed=session.seed,
        controllers=Controllers(
            player=controllers[Team.PLAYER], opponent=controllers[Team.OPPONENT]
        ),
        cursor=session.cursor,
        total=session.total,
        due=session.due,
        state=_state_view(state),
        forecast=_forecast(state),
        commands=_legal_commands(state)
        if session.due == "manual"
        else LegalCommands(moves=[], skills=[], end_turn=[]),
    )


@router.get("/controllers")
def list_controllers() -> list[str]:
    """Lists the names of the controllers that can play a team, besides `manual`."""
    return list(CONTROLLERS)


@router.post("/battles")
def start_battle(
    body: NewBattle, project: OpenProject, sessions: Sessions
) -> BattleView:
    """Starts a battle of a playable scenario and answers its view.

    A scenario that cannot be played is refused (422) with the reason its
    library entry gives, and a controller that does not exist (422) with the
    field `controllers.<team>`.
    """
    state = project.state()
    entry = find_entry(state, "scenarios", body.scenario)
    if entry.unplayable_reason is not None:
        raise StudioError(
            entry.unplayable_reason, status=422, field="scenario", path=entry.path
        )
    session = BattleSession(
        state.catalog,
        body.scenario,
        body.seed,
        {
            Team.PLAYER: body.controllers.player,
            Team.OPPONENT: body.controllers.opponent,
        },
    )
    sessions.add(session)
    return battle_view(session)


@router.get("/battles/{battle_id}")
def get_battle(battle_id: str, sessions: Sessions) -> BattleView:
    """Answers the view of a battle."""
    return battle_view(sessions.get(battle_id))


@router.post("/battles/{battle_id}/commands")
def give_command(battle_id: str, body: PlayCommand, sessions: Sessions) -> BattleView:
    """Carries out a command of the unit in turn.

    A command the rules refuse is answered with 422 and the rules' reason as
    the message. Commands after the cursor are discarded.
    """
    session = sessions.get(battle_id)
    session.execute(body.command)
    return battle_view(session)


@router.post("/battles/{battle_id}/step")
def step_battle(battle_id: str, sessions: Sessions) -> BattleView:
    """Carries out one command: the next of the history, else a controller's.

    Refused (409) when the battle is over or the team in turn is manual and the
    history has nothing left.
    """
    session = sessions.get(battle_id)
    session.step()
    return battle_view(session)


@router.post("/battles/{battle_id}/run")
def run_battle(battle_id: str, sessions: Sessions) -> BattleView:
    """Steps until the battle is over or a manual team has to command."""
    session = sessions.get(battle_id)
    session.run()
    return battle_view(session)


@router.post("/battles/{battle_id}/goto")
def goto_battle(battle_id: str, body: GoTo, sessions: Sessions) -> BattleView:
    """Moves the battle to a point of its history, which is kept."""
    session = sessions.get(battle_id)
    session.goto(body.index)
    return battle_view(session)


@router.delete("/battles/{battle_id}", status_code=204)
def delete_battle(battle_id: str, sessions: Sessions) -> Response:
    """Forgets a battle."""
    sessions.drop(battle_id)
    return Response(status_code=204)
