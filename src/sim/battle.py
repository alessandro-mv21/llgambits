from collections import deque
from collections.abc import Iterator

from src.sim.actions import Action
from src.sim.board import Board
from src.sim.controller import Controller
from src.sim.effects import Effect
from src.sim.events import Event
from src.sim.skills import SkillDef
from src.sim.state import BattleState, TurnState
from src.sim.timeline import get_delta_time, next_unit_id
from src.sim.unit import BattleUnit


def new_battle_state(
    board: Board, units: list[BattleUnit], skills: list[SkillDef] | None = None
) -> BattleState:
    """Build the initial state: everyone starts as if they just ended a turn."""
    catalog = {skill.id: skill for skill in skills or []}
    if len(catalog) != len(skills or []):
        raise ValueError("Skill IDs must be unique.")
    for unit in units:
        for skill_id in unit.skill_ids:
            if skill_id not in catalog:
                raise ValueError(f"Unit {unit.id} has unknown skill {skill_id}.")
    state = BattleState(
        board=board,
        units={unit.id: unit for unit in units},
        next_action_time={unit.id: get_delta_time(unit) for unit in units},
        turn_state=TurnState(unit_id=""),  # placeholder, the timeline needs a state
        skills=catalog,
    )
    state.turn_state = TurnState(unit_id=next_unit_id(state))
    return state


# Guard against effects that keep triggering each other (e.g. counter vs counter)
MAX_EFFECTS_PER_ACTION = 1000


def execute_action(state: BattleState, action: Action) -> list[Event]:
    # verify legality of the action
    action.validate(state)
    # resolve the action into effects, then apply them to the state
    return apply_effects(state, action.resolve(state))


def apply_effects(state: BattleState, effects: list[Effect]) -> list[Event]:
    """Apply effects depth-first: the children of an effect run right after it,
    before its siblings, in the order they were returned."""
    events: list[Event] = []
    queue = deque(effects)
    applied = 0
    while queue:
        applied += 1
        if applied > MAX_EFFECTS_PER_ACTION:
            raise RuntimeError(
                f"More than {MAX_EFFECTS_PER_ACTION} effects in one action: "
                "effects are probably triggering each other in a loop."
            )
        children, emitted_events = queue.popleft().apply(state)
        events.extend(emitted_events)
        # extendleft inserts one at a time, so reverse to keep the declared order
        queue.extendleft(reversed(children))
    return events


class Battle:
    state: BattleState
    controllers: dict[str, Controller]

    def __init__(
        self, board: Board, units: list[BattleUnit], controllers: dict[str, Controller]
    ):
        self.state = new_battle_state(board, units)
        self.controllers = controllers

    def run(self) -> Iterator[list[Event]]:
        """Yield one action's events at a time until a team is defeated.

        Iteration drives the battle: execution pauses after each action so the
        caller can present its events and the updated state. Controller.decide
        still runs synchronously when the caller requests the next action.
        """
        while self.state.defeated_team() is None:
            yield self.step()

    def step(self) -> list[Event]:
        current_unit_id = self.state.turn_state.unit_id
        controller = self.controllers.get(current_unit_id)
        if controller is None:
            raise ValueError(f"No controller for unit {current_unit_id}")
        action = controller.decide(self.state, current_unit_id)
        return execute_action(self.state, action)
