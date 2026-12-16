"""What every effect is made of: the interface, the call and the handlers.

An effect changes the state of a battle and says what happened: `apply` returns
the events it emits and the effects that continue its process (its children).
`Battle.drain` applies effects one at a time and answers their events with
reactions.

The effects written in files (`EffectDef`) are applied through `Do`, which gives
each type its `Handler`. Handlers register themselves with `handles`, in the
modules that `src.engine.effects` imports.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol, cast

from src.engine.defs.base import Cell
from src.engine.defs.effects import EffectDef
from src.engine.events import Event, EventKind, HitSnapshot
from src.engine.state import BattleState, UnitState


@dataclass(frozen=True)
class Applied:
    """What an effect did once applied.

    Attributes:
        events: Events it emitted, in order. The effect builds them fresh and
            never changes them afterwards.
        children: Effects that continue its process, in order. They are applied
            right after the reactions to its events.
    """

    events: tuple[Event, ...] = ()
    children: tuple[Effect, ...] = ()


class Effect(Protocol):
    """A change to the state of a battle."""

    def apply(self, state: BattleState) -> Applied:
        """Changes the state.

        Args:
            state: The battle.

        Returns:
            The events emitted and the children to apply next.
        """
        ...


@dataclass(frozen=True)
class Call:
    """Who an effect written in a file acts for and on.

    Attributes:
        me: Id of the unit that is "I" for the effect: whoever uses the skill
            or carries the reaction; None for the direction of the battle.
        source: Id of the unit the effect comes from, which `damage` by power
            reads the attack of; None if there is none.
        recipient: What the effect acts on: a unit (its id), a cell, or
            nothing.
        event: The event the effect answers, if it comes from a reaction.
        hit: The hit the effect belongs to, if any.
        skill: Id of the skill the effect comes from, if any.
        from_reaction: Whether a reaction produced the effect.
        status: Number of the status instance whose reaction produced the
            effect, if it was one.
    """

    me: str | None
    source: str | None
    recipient: str | Cell | None
    event: Event | None = None
    hit: HitSnapshot | None = None
    skill: str | None = None
    from_reaction: bool = False
    status: int | None = None


Handler = Callable[[BattleState, EffectDef, Call], Applied]
"""Applies one type of effect: the state, the effect and who it acts for."""

HANDLERS: dict[str, Handler] = {}
"""Handler of each type of effect, by the `type` written in files."""


def handles[F: Callable[..., Applied]](*types: str) -> Callable[[F], F]:
    """Registers a function as the handler of some types of effect.

    Args:
        *types: The `type` of the effects it applies.

    Returns:
        A decorator that registers the function and returns it unchanged.
    """

    def register(handler: F) -> F:
        for kind in types:
            HANDLERS[kind] = cast(Handler, handler)
        return handler

    return register


def recipient_unit(state: BattleState, call: Call) -> UnitState:
    """Gives the unit an effect acts on.

    Args:
        state: The battle.
        call: The call of an effect whose recipient is a unit.

    Returns:
        The unit.
    """
    assert isinstance(call.recipient, str), "the effect acts on a unit"
    return state.units[call.recipient]


def skipped(effect: EffectDef, call: Call, why: str) -> Applied:
    """Builds the result of an effect that did nothing, and says why.

    Args:
        effect: The effect.
        call: Who it acted for and on.
        why: The reason: `condition`, `chance`, `no_recipient`, `out_of_reach`,
            `not_fighting`, `not_ko` or `occupied`.

    Returns:
        An `Applied` with the `effect_skipped` event, which only the log keeps.
    """
    data = {"effect": effect.type, "recipient": call.recipient, "why": why}
    return Applied(events=(Event(EventKind.EFFECT_SKIPPED, data=data),))
