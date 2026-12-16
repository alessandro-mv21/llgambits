"""A battle: the state and the loop that applies effects and answers events."""

from collections import deque
from collections.abc import Sequence
from copy import deepcopy
from dataclasses import dataclass, replace

from src.engine.catalog import Catalog
from src.engine.commands import IllegalCommand, command_effects, validate
from src.engine.constants import COMMAND_CAP, EFFECT_CAP
from src.engine.defs.base import Result
from src.engine.defs.commands import Command
from src.engine.dice import NeutralDice
from src.engine.effects.base import Effect
from src.engine.effects.movement import Commanded
from src.engine.effects.turn import CloseTurn, EndBattle, NextEntry, StartBattle
from src.engine.events import Event, EventKind
from src.engine.outcome import check_outcome
from src.engine.reactions import (
    Listener,
    listeners,
    reaction_effects,
    spend_limit,
    triggered,
)
from src.engine.setup import new_state
from src.engine.state import BattleState, Outcome
from src.engine.timeline import CHARGE_PREFIX, next_entry

Lineage = tuple[str, ...]
"""Keys of the reaction instances an effect descends from, the first one first."""


@dataclass(frozen=True)
class Pending:
    """An effect waiting in the queue of `Battle.drain`.

    Attributes:
        effect: The effect.
        lineage: Keys of the reaction instances it descends from.
        reaction: Index in the log of the `reaction_fired` report of the
            nearest of them, `None` if it descends from none. Every event
            logged while the effect is applied has this value in
            `Event.reaction`.
    """

    effect: Effect
    lineage: Lineage
    reaction: int | None


@dataclass(frozen=True)
class Simulation:
    """What a command would do, played on a copy of the battle.

    Attributes:
        state: The copy, after the command and everything it causes. It is a
            scratch state owned by whoever asked for the simulation, who can
            read it or change it without affecting the battle; it has neutral
            dice.
        events: The events the command added to the log of the copy, in
            order, those that are only for the log included.
    """

    state: BattleState
    events: list[Event]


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

    def start(self) -> None:
        """Starts the battle and goes on until the first command is due.

        A chain of its own. First come the `numeric_overflow` events of the
        calculations noted since `create`: those of the setup (the starting hit
        points of a unit) and those of any question asked on the battle
        meanwhile. Then the battle is announced, then `consequences` starts
        the first turn, and whatever turns pass by themselves.
        """
        self.begin_chain()
        self._report_overflows()
        self.drain([StartBattle()])
        self.consequences()

    def execute(self, command: Command) -> None:
        """Carries out a command of the unit in turn.

        A command that `validate` refuses raises `IllegalCommand` and changes
        nothing. A turn that has already had `COMMAND_CAP` commands accepts no
        more: the battle ends as interrupted (`Outcome(INTERRUPTED,
        "command_cap", ...)`) and its announcement is drained as a chain of its
        own, with the reactions that answer it. Otherwise a new chain begins
        and the effects are `Commanded` (which counts the command in the turn)
        followed by those of `command_effects`; then `consequences` moves the
        battle on, in the same chain, until the next command is due or the
        battle is over.

        What `validate` calculates for a legal command is part of the battle:
        if a calculation went beyond 64 bits, its `numeric_overflow` events
        are the first of the command, before the effects. An illegal command
        changes nothing, `state.overflows` included.

        Args:
            command: The command to carry out.

        Raises:
            IllegalCommand: If the rules do not allow the command: before the
                battle has started, when it is over, or whatever `validate`
                says.
        """
        state = self.state
        asked, state.overflows = state.overflows, []
        reason = validate(state, command)
        if reason is not None:
            state.overflows = asked
            raise IllegalCommand(reason)
        assert state.turn is not None, "a legal command is given during a turn"
        self._report_overflows()
        if state.turn.commands >= COMMAND_CAP:
            self._end(Outcome(Result.INTERRUPTED, "command_cap", state.battle_turns))
            return
        self.begin_chain()
        self.drain([Commanded(), *command_effects(state, command)])
        self.consequences()

    def simulate(self, command: Command) -> Simulation:
        """Plays a command on a copy of the battle, to see what it would do.

        The copy has `NeutralDice`: every chance below 100 percent fails, one
        of 100 succeeds, a critical hit needs a critical chance of 100 and the
        roll of the damage is 100. The battle itself is left as it was: its
        state, dice and effect count are not touched, so previews can be asked
        for as many times as wanted and never change what follows. The copy
        shares what never changes (definitions, the grid, the events already
        in the log) and copies the rest.

        Args:
            command: The command to simulate.

        Returns:
            The copy after the command and the events it added to the log.

        Raises:
            IllegalCommand: If `execute` would refuse the command, for the
                same reasons.
        """
        scratch = Battle(deepcopy(self.state))
        scratch.state.dice = NeutralDice()
        known = len(scratch.state.log)
        scratch.execute(command)
        return Simulation(scratch.state, scratch.state.log[known:])

    def consequences(self) -> None:
        """Moves the battle on after the effects of a command have settled.

        This goes on in the chain of the command that caused it: it does not
        begin a new one, so the effects of the turns that follow count toward
        the cap. Repeating until it stops, it looks at each of these in turn:

        1. If the battle has an outcome, it does nothing more.
        2. If the objectives give one (`check_outcome`), the outcome is set and
           announced. Each time they are checked, the calculations that went
           beyond 64 bits are reported first, as `numeric_overflow` events.
        3. If a turn is being played, and its unit fights and the turn is
           neither skipped nor lost (its unit was knocked out during it, even if
           revived since), it waits for the next command.
        4. If a turn is being played otherwise, the turn is closed.
        5. Else the next entry of the timeline is taken: with none the battle
           ends in a draw (reason `no_one_can_act`), and so it does for a turn
           that would start after the turn limit of the scenario (reason
           `turn_limit`).
        """
        state = self.state
        while state.outcome is None:
            state.overflows.clear()
            outcome = check_outcome(state)
            self._report_overflows()
            turn = state.turn
            if outcome is not None:
                self._end(outcome)
            elif turn is None:
                self._take_next_entry()
            elif state.units[turn.unit].fighting and not (
                turn.skipped or turn.knocked_out
            ):
                return
            else:
                self.drain([CloseTurn()])

    def _take_next_entry(self) -> None:
        """Gives the turn to the next entry of the timeline, or ends the battle.

        Nobody to give it to is a draw, and so is a turn that would start
        after the turn limit of the scenario.
        """
        state = self.state
        entry = next_entry(state)
        if entry is None:
            self._end(Outcome(Result.DRAW, "no_one_can_act", state.battle_turns))
            return
        is_turn = not entry[1].startswith(CHARGE_PREFIX)
        if is_turn and state.battle_turns >= state.scenario.turn_limit:
            self._end(Outcome(Result.DRAW, "turn_limit", state.battle_turns))
        else:
            self.drain([NextEntry()])

    def _report_overflows(self, reaction: int | None = None) -> None:
        """Writes a `numeric_overflow` event for each name in `state.overflows`.

        A name that was noted several times is written once, and the names
        keep the order in which they were first noted. No reaction answers the
        events: they are only for the log.

        Args:
            reaction: The `Event.reaction` of the events: that of the effect
                whose calculations they report, `None` for those made outside
                any effect.
        """
        state = self.state
        for where in dict.fromkeys(state.overflows):
            state.log.append(
                Event(
                    EventKind.NUMERIC_OVERFLOW, data={"where": where}, reaction=reaction
                )
            )

    def _end(self, outcome: Outcome) -> None:
        """Sets the outcome and announces it, with reactions answering it.

        The announcement is a chain of its own, so that the cap of effects
        cannot swallow it.
        """
        self.state.outcome = outcome
        self.begin_chain()
        self.drain([EndBattle()])

    def drain(self, effects: Sequence[Effect]) -> None:
        """Applies effects and everything they cause, until nothing is left.

        Effects wait in a queue, each with its lineage (the keys of the
        reaction instances it descends from) and its reaction (the index in
        the log of the `reaction_fired` report of the nearest of them, `None`
        if there is none). Taking the first one:

        1. `state.overflows` and `state.fallen_statuses` are emptied and the
           effect is applied, which changes the state.
        2. Its events are handled one at a time, in order: an event goes in
           the log and is immediately followed there by the reports
           (`reaction_fired`, `reaction_blocked`) of the reactions that answer
           it (`listeners`, `triggered`), all of them on the state the effect
           left, so none sees the effects of another. Then the next event.
        3. A reaction whose key is already in the lineage does not fire: a
           `reaction_blocked` event says so. Any other one spends its limit,
           logs `reaction_fired` and queues its effects, with its key added to
           the lineage and the index of its report as the reaction.
        4. The calculations that went beyond 64 bits meanwhile, while the
           effect was applied and its events answered, are reported after
           all of that: a `numeric_overflow` event for each different name in
           `state.overflows`, in the order each first appeared. Nothing
           answers them.
        5. The queue becomes: the effects of the reactions, then the children
           of the effect (with its lineage and reaction), then what was
           already waiting.

        Every event logged while an effect is applied (its own, the reports of
        the reactions answering them, its `numeric_overflow` events) has the
        reaction of that effect in `Event.reaction`. The `battle_ended` of the
        effect cap is logged outside any effect and has `None`.

        The effect that would be the `EFFECT_CAP` + 1 of the chain is not
        applied. If the battle is not over, it ends as interrupted
        (`Outcome(INTERRUPTED, "effect_cap", ...)`) and its `battle_ended` goes
        in the log without any reaction answering it; the queue is dropped.

        Args:
            effects: The effects to apply, in order, with an empty lineage and
                no reaction.
        """
        state = self.state
        queue = deque(Pending(effect, (), None) for effect in effects)
        while queue:
            pending = queue.popleft()
            if self._chain == EFFECT_CAP:
                self._interrupt()
                return
            self._chain += 1
            state.applied += 1
            state.overflows.clear()
            state.fallen_statuses.clear()
            applied = pending.effect.apply(state)
            first: list[Pending] = []
            for event in applied.events:
                first += self._answer(event, pending.lineage, pending.reaction)
            self._report_overflows(pending.reaction)
            first += [
                Pending(child, pending.lineage, pending.reaction)
                for child in applied.children
            ]
            queue.extendleft(reversed(first))

    def _answer(
        self, event: Event, lineage: Lineage, reaction: int | None
    ) -> list[Pending]:
        """Logs an event and fires the reactions that answer it.

        Args:
            event: The event, just emitted.
            lineage: Lineage of the effect that emitted it.
            reaction: Reaction of the effect that emitted it. The event and the
                reports of the reactions that answer it are logged with it.

        Returns:
            The effects of the reactions that fired, in order, each with its
            lineage and the index of the `reaction_fired` report of its
            reaction.
        """
        state = self.state
        index = len(state.log)
        state.log.append(replace(event, reaction=reaction))
        queued: list[Pending] = []
        for listener in listeners(state, event):
            if not triggered(state, listener, event):
                continue
            if listener.key in lineage:
                state.log.append(
                    self._report(EventKind.REACTION_BLOCKED, listener, index, reaction)
                )
                continue
            spend_limit(state, listener)
            fired = len(state.log)
            state.log.append(
                self._report(EventKind.REACTION_FIRED, listener, index, reaction)
            )
            longer = (*lineage, listener.key)
            queued += [
                Pending(effect, longer, fired)
                for effect in reaction_effects(listener, event)
            ]
        return queued

    @staticmethod
    def _report(
        kind: EventKind, listener: Listener, index: int, reaction: int | None
    ) -> Event:
        """Builds the log-only event about a reaction and the event it answers.

        Args:
            kind: `REACTION_FIRED` or `REACTION_BLOCKED`.
            listener: The reaction.
            index: Index in the log of the event it answers.
            reaction: The `Event.reaction` of the report: that of the event it
                answers.
        """
        return Event(
            kind, data={"instance": listener.key, "event": index}, reaction=reaction
        )

    def _interrupt(self) -> None:
        """Ends the battle at the effect cap, if it is not over already."""
        state = self.state
        if state.outcome is None:
            state.outcome = Outcome(
                Result.INTERRUPTED, "effect_cap", state.battle_turns
            )
            state.log.append(state.outcome.to_event())
