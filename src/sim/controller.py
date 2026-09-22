import logging
from collections.abc import Callable
from typing import Protocol

from src.sim.actions import Action
from src.sim.state import BattleState

logger = logging.getLogger(__name__)


class Controller(Protocol):
    def decide(self, state: BattleState, unit_id: str) -> Action: ...


class HumanController:
    def __init__(self, read_action: Callable[[BattleState, str], Action]) -> None:
        self.read_action = read_action

    def decide(self, state: BattleState, unit_id: str) -> Action:
        while True:
            try:
                proposed = self.read_action(state, unit_id)
                proposed.validate(state)
            except ValueError as error:
                logger.warning("Azione non valida: %s", error)
                continue
            return proposed
