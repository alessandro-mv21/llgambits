"""The objectives of a battle and the outcome they give."""

from src.engine.conditions import Context, holds
from src.engine.defs.base import Result, Team
from src.engine.state import BattleState, Outcome


def _team_out(state: BattleState, team: Team) -> bool:
    """Tells whether a team has lost its presence on the field.

    A team that has bosses is out when none of them is on the field, whatever
    the other units do; a team without any is out when it has no unit on the
    field. A boss that is KO, exited or still in the reserve is not on the field.
    """
    members = [unit for unit in state.units.values() if unit.team is team]
    bosses = [unit for unit in members if unit.boss]
    return not any(unit.on_field for unit in bosses or members)


def _holding(state: BattleState) -> list[tuple[str, Result]]:
    """Lists the objectives that hold, as their id and result, in order."""
    objectives = state.scenario.objectives
    if not objectives:
        defaults = [
            ("opponents_out", Result.VICTORY, Team.OPPONENT),
            ("players_out", Result.DEFEAT, Team.PLAYER),
        ]
        return [
            (objective_id, result)
            for objective_id, result, team in defaults
            if _team_out(state, team)
        ]
    return [
        (objective.id, objective.result)
        for objective in objectives
        if state.objectives[objective.id]
        and holds(state, objective.condition, Context())
    ]


def check_outcome(state: BattleState) -> Outcome | None:
    """Looks at the objectives of the battle to see whether it is over.

    The objectives are those of the scenario that are active, in the order the
    scenario writes them, each asked with a context that has no "I" and no
    event. A scenario that writes none has two: `opponents_out`, a victory,
    when the opponents are out, and `players_out`, a defeat, when the players
    are. A team is out when it has no boss on the field, or no unit on the
    field if it has no boss at all (a boss that is KO, exited or in the
    reserve is not on the field).

    Args:
        state: The battle.

    Returns:
        None if no objective holds. Else the outcome with the reason
        `objective`, the turns started so far and the ids of the objectives
        that hold; its result is theirs if they all agree, a draw if they do
        not (one victory and one defeat, or any two different results).
    """
    holding = _holding(state)
    if not holding:
        return None
    results = {result for _, result in holding}
    result = results.pop() if len(results) == 1 else Result.DRAW
    return Outcome(
        result,
        "objective",
        state.battle_turns,
        tuple(objective_id for objective_id, _ in holding),
    )
