"""Battle setup and execution: building the state, running commands and effects."""

from collections import deque
from collections.abc import Iterator

from src.sim.board import Board
from src.sim.commands import Command
from src.sim.controller import Controller
from src.sim.effects import Effect
from src.sim.events import Event
from src.sim.skills import SkillDef
from src.sim.state import BattleState, TurnState
from src.sim.timeline import next_unit_id, turn_delay
from src.sim.unit import BattleUnit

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


def new_battle_state(
    board: Board, units: list[BattleUnit], skills: list[SkillDef] | None = None
) -> BattleState:
    """Build the initial state of a battle.

    Every unit is scheduled as if it had just ended a turn at tick 0, so the
    first turn goes to the fastest unit.

    Args:
        board: The grid of the battle.
        units: The units taking part; the state keeps these same objects.
        skills: The skill catalog of the battle.

    Returns:
        The state at the start of the first turn.

    Raises:
        ValueError: If units is empty, two skills share an ID or a unit has a
            skill that is not in the catalog.
    """
    units_by_id = {unit.id: unit for unit in units}
    next_turn_time = {unit.id: turn_delay(unit) for unit in units}
    return BattleState(
        board=board,
        units=units_by_id,
        next_turn_time=next_turn_time,
        turn_state=TurnState(unit_id=next_unit_id(units_by_id, next_turn_time)),
        skills=_skill_catalog(skills or [], units),
    )


def execute_command(state: BattleState, command: Command) -> list[Event]:
    """Validate a command, then apply the effects it resolves into.

    Does not check whether the battle is already over.

    Args:
        state: The battle state to modify in place.
        command: The command to execute.

    Returns:
        The events emitted by the effects, in order.

    Raises:
        IllegalCommandError: If the command is illegal; the state is unchanged.
    """
    command.validate(state)
    return apply_effects(state, command.resolve(state))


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
    """

    state: BattleState
    controllers: dict[str, Controller]

    def __init__(
        self,
        board: Board,
        units: list[BattleUnit],
        controllers: dict[str, Controller],
        skills: list[SkillDef] | None = None,
    ):
        """Build the initial state of the battle.

        Args:
            board: The grid of the battle.
            units: The units taking part.
            controllers: The controller of each unit, by unit ID.
            skills: The skill catalog of the battle.

        Raises:
            ValueError: If units is empty, two skills share an ID or a unit has
                a skill that is not in the catalog.
        """
        self.state = new_battle_state(board, units, skills)
        self.controllers = controllers

    def run(self) -> Iterator[list[Event]]:
        """Run the battle until a team is defeated.

        The battle advances only while the caller iterates: each iteration
        asks the current unit's controller for a command and executes it.

        Yields:
            The events of each executed command.
        """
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
