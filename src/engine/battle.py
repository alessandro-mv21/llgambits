"""A battle: the state and the loop that applies effects and answers events."""

from collections import deque
from collections.abc import Sequence

from src.engine.catalog import Catalog
from src.engine.constants import EFFECT_CAP
from src.engine.defs.base import Result
from src.engine.effects.base import Effect
from src.engine.events import Event, EventKind
from src.engine.reactions import (
    Listener,
    listeners,
    reaction_effects,
    spend_limit,
    triggered,
)
from src.engine.setup import new_state
from src.engine.state import BattleState, Outcome

Origin = tuple[str, ...]
"""Keys of the reaction instances an effect descends from, the first one first."""


class Battle:
    """A battle being fought.

    Attributes:
        state: Everything that changes in the battle.
    """

    def __init__(self, state: BattleState) -> None:
        """Wraps a state.

        Args:
            state: The state to fight on.
        """
        self.state = state
        self._chain = 0

    @classmethod
    def create(cls, catalog: Catalog, scenario_id: str, seed: int) -> Battle:
        """Creates a battle that has not started.

        Args:
            catalog: Definitions the battle uses.
            scenario_id: Id of the scenario in the catalog.
            seed: Seed of the dice of the battle.

        Returns:
            The battle, on the state `new_state` makes.
        """
        return cls(new_state(catalog, scenario_id, seed))

    def begin_chain(self) -> None:
        """Starts counting the effects of a new chain from 0.

        A chain is everything one command causes. Whoever starts one calls
        this first, so that the cap of `EFFECT_CAP` effects counts per chain.
        """
        self._chain = 0

    def drain(self, effects: Sequence[Effect]) -> None:
        """Applies effects and everything they cause, until nothing is left.

        Effects wait in a queue, each with its origin: the keys of the reaction
        instances it descends from. Taking the first one:

        1. Its effect is applied, which changes the state.
        2. Its events are handled one at a time, in order: an event goes in
           the log and is immediately followed there by the reports
           (`reaction_fired`, `reaction_blocked`) of the reactions that answer
           it (`listeners`, `triggered`), all of them on the state the effect
           left, so none sees the effects of another. Then the next event.
        3. A reaction whose key is already in the origin does not fire: a
           `reaction_blocked` event says so. Any other one spends its limit,
           logs `reaction_fired` and queues its effects, with its key added to
           the origin.
        4. The queue becomes: the effects of the reactions, then the children
           of the effect (with its origin), then what was already waiting.

        The effect that would be the `EFFECT_CAP` + 1 of the chain is not
        applied. If the battle is not over, it ends as interrupted
        (`Outcome(INTERRUPTED, "effect_cap", ...)`) and its `battle_ended` goes
        in the log without any reaction answering it; the queue is dropped.

        Args:
            effects: The effects to apply, in order, with an empty origin.
        """
        state = self.state
        queue: deque[tuple[Effect, Origin]] = deque((effect, ()) for effect in effects)
        while queue:
            effect, origin = queue.popleft()
            if self._chain == EFFECT_CAP:
                self._interrupt()
                return
            self._chain += 1
            state.applied += 1
            applied = effect.apply(state)
            first: list[tuple[Effect, Origin]] = []
            for event in applied.events:
                first += self._answer(event, origin)
            first += [(child, origin) for child in applied.children]
            queue.extendleft(reversed(first))

    def _answer(self, event: Event, origin: Origin) -> list[tuple[Effect, Origin]]:
        """Logs an event and fires the reactions that answer it.

        Args:
            event: The event, just emitted.
            origin: Origin of the effect that emitted it.

        Returns:
            The effects of the reactions that fired, in order, each with its
            origin.
        """
        state = self.state
        index = len(state.log)
        state.log.append(event)
        queued: list[tuple[Effect, Origin]] = []
        for listener in listeners(state, event):
            if not triggered(state, listener, event):
                continue
            if listener.key in origin:
                state.log.append(
                    self._report(EventKind.REACTION_BLOCKED, listener, index)
                )
                continue
            spend_limit(state, listener)
            state.log.append(self._report(EventKind.REACTION_FIRED, listener, index))
            longer = (*origin, listener.key)
            queued += [(effect, longer) for effect in reaction_effects(listener, event)]
        return queued

    @staticmethod
    def _report(kind: EventKind, listener: Listener, index: int) -> Event:
        """Builds the log-only event about a reaction and the event it answers."""
        return Event(kind, data={"instance": listener.key, "event": index})

    def _interrupt(self) -> None:
        """Ends the battle at the effect cap, if it is not over already."""
        state = self.state
        if state.outcome is None:
            state.outcome = Outcome(
                Result.INTERRUPTED, "effect_cap", state.battle_turns
            )
            state.log.append(state.outcome.to_event())
