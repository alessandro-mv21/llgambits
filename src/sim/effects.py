from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.events import DamagedEvent, Event, KOEvent, MovedEvent, TurnEndedEvent
from src.sim.state import BattleState, TurnState
from src.sim.timeline import get_delta_time, next_unit_id


@dataclass(frozen=True, kw_only=True)
class Effect(ABC):
    @abstractmethod
    def apply(self, state: BattleState) -> tuple[list[Effect], list[Event]]: ...


@dataclass(frozen=True, kw_only=True)
class MoveEffect(Effect):
    unit_id: str
    destination: BoardPosition

    def apply(self, state: BattleState) -> tuple[list[Effect], list[Event]]:
        effects: list[Effect] = []
        events: list[Event] = []
        unit = state.get_unit_from_id(self.unit_id)
        origin = unit.position
        unit.position = self.destination
        events.append(
            MovedEvent(
                unit_id=self.unit_id, origin=origin, destination=self.destination
            )
        )
        return effects, events


@dataclass(frozen=True, kw_only=True)
class DamageEffect(Effect):
    unit_id: str
    target_id: str
    damage: int

    def apply(self, state: BattleState) -> tuple[list[Effect], list[Event]]:
        effects: list[Effect] = []
        events: list[Event] = []
        target_unit = state.get_unit_from_id(self.target_id)
        hp_before = target_unit.current_hp
        target_unit.current_hp = max(0, target_unit.current_hp - self.damage)
        events.append(
            DamagedEvent(
                unit_id=self.unit_id,
                target_id=self.target_id,
                damage=hp_before - target_unit.current_hp,
                remaining_hp=target_unit.current_hp,
            )
        )
        if target_unit.current_hp == 0:
            effects.append(KOEffect(unit_id=self.target_id))
        return effects, events


@dataclass(frozen=True, kw_only=True)
class KOEffect(Effect):
    unit_id: str

    def apply(self, state: BattleState) -> tuple[list[Effect], list[Event]]:
        effects: list[Effect] = []
        events: list[Event] = []
        state.next_action_time.pop(self.unit_id, None)
        events.append(KOEvent(unit_id=self.unit_id))
        return effects, events


@dataclass(frozen=True, kw_only=True)
class SpendMoveEffect(Effect):
    unit_id: str

    def apply(self, state: BattleState) -> tuple[list[Effect], list[Event]]:
        effects: list[Effect] = []
        events: list[Event] = []
        state.turn_state.has_moved = True
        return effects, events


@dataclass(frozen=True, kw_only=True)
class SpendActionEffect(Effect):
    unit_id: str

    def apply(self, state: BattleState) -> tuple[list[Effect], list[Event]]:
        effects: list[Effect] = []
        events: list[Event] = []
        state.turn_state.has_acted = True
        return effects, events


@dataclass(frozen=True, kw_only=True)
class EndTurnEffect(Effect):
    unit_id: str

    def apply(self, state: BattleState) -> tuple[list[Effect], list[Event]]:
        effects: list[Effect] = []
        events: list[Event] = []
        unit = state.get_unit_from_id(self.unit_id)
        state.next_action_time[self.unit_id] += get_delta_time(unit)
        state.turn_state = TurnState(unit_id=next_unit_id(state))
        events.append(TurnEndedEvent(unit_id=self.unit_id))
        return effects, events
