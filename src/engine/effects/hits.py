"""Hits: the phases of an attack, and the effects that reactions use to change it.

A hit is an attempt by a unit to hurt another with a skill. It is the `damage`
effect of a skill (anywhere else, `damage` is indirect damage: no dodge, no
roll, no reactions to hits). Each phase is an effect and the next one is its
child, so the reactions to the events of a phase come before the next phase:

    StartHit -> AnnounceHit -> HitDamage -> ConcludeHit

1. `StartHit`, the defensive roll. A target that does not fight (KO, off the
   field) is not hit at all: no number, no roll, no event. Otherwise the hit
   is created in `BattleState.hits` with a number from `new_number`, the
   direction it comes from is noted and three numbers are drawn, always all
   three and always in this order, so that changing a probability never moves
   the numbers of the hits that follow: the dodge (`percent`, 0 to 99), the
   damage roll (`damage_roll`, 95 to 105) and the critical roll (`percent`).
   The hit is critical if its roll is below the `crit_chance` of the source;
   that statistic is read before the hit is known to be critical, so a
   modifier that asks "if the hit is critical" does not count for it. The
   hit is dodged if its roll is below the `dodge_chance` of the target, read
   knowing whether the hit is critical. A dodged hit emits `hit_evaded` and
   goes straight to `ConcludeHit` (`evaded`): it does no damage, uses neither
   the roll nor the critical, and its target keeps every status that a hit
   taken would consume. Any other hit emits nothing and goes on to
   `AnnounceHit`.
2. `AnnounceHit` emits `hit_incoming`. Reactions to it can reduce the hit
   (`reduce_hit`) or cancel it (`cancel_hit`): both change the hit that the
   event names, and only if it is still in progress.
3. `HitDamage` reads the hit as the reactions left it. A target that does not
   fight any longer (it was knocked out by a reaction to the announcement)
   takes nothing: `ConcludeHit` (`missed`). A canceled hit emits `hit_absorbed`
   and goes to `ConcludeHit` (`absorbed`), even if it was also reduced. Else
   the damage is computed (`hit_damage`) and dealt: a `damage` event that
   carries the hit, then the `KnockOut` of the target if it has no hit points
   left, then `ConcludeHit` (`landed`).
4. `ConcludeHit` takes the hit out of `BattleState.hits` and emits
   `hit_concluded` with its outcome (`evaded`, `absorbed`, `missed` or
   `landed`). Reactions to this event (a counterattack) see a hit that is no
   longer in progress, so a `reduce_hit` or `cancel_hit` there does nothing.

Every event of a hit has the source as its cause, the target as its subject
and a snapshot of the hit (`Hit.snapshot`), so the reactions that run after
the hit has changed still read what it was when the event happened.

Example: the Boss (30 attack) uses a physical skill of power 100 on Ultima
(defence 5, `dodge_chance` 20, 40 of 80 HP), the numbers drawn being dodge 57,
roll 100 and critical 83. 57 is not below 20, so the hit is not dodged; 83 is
not below the Boss's 10, so it is not critical. A reaction of Ultima to
`hit_incoming` reduces the hit by 30%. The damage steps are base 30, defence 25,
roll 25, multiplier 25, reduction 17: Ultima keeps 23 HP, and the events are
`hit_incoming`, `damage` (17, with the hit) and `hit_concluded` (`landed`).
With the dodge drawn 12 instead, the events are `hit_evaded` and
`hit_concluded` (`evaded`), and the roll and the critical are drawn all the
same.

The `damage` effect, which opens a hit or does indirect damage, lives here
because it creates `StartHit`, which in turn deals its damage with
`life.deal_damage`.
"""

from dataclasses import dataclass

from src.engine.damage import hit_damage, indirect_damage
from src.engine.defs.base import Direction
from src.engine.defs.effects import CancelHitEffect, DamageEffect, ReduceHitEffect
from src.engine.effects.base import (
    Applied,
    Call,
    handles,
    recipient_unit,
    skipped,
)
from src.engine.effects.life import deal_damage
from src.engine.events import Event, EventKind
from src.engine.space import hit_direction
from src.engine.state import BattleState, Hit
from src.engine.stats import stat


def _direction(state: BattleState, source: str, target: str) -> Direction:
    """Tells where a hit comes from, as things stand now.

    Args:
        state: The battle.
        source: Id of the unit that makes the hit.
        target: Id of the unit that receives it.

    Returns:
        The direction from the cell of the source and the facing of the target
        (`hit_direction`); in front if the source has no cell, which is the case
        without a grid, or if it has left the field.
    """
    attacker = state.units[source].position
    if attacker is None:
        return Direction.FRONT
    unit = state.units[target]
    assert unit.position is not None and unit.facing is not None, (
        "a unit that fights on a grid has a cell and a facing"
    )
    return hit_direction(attacker, unit.position, unit.facing)


def _event(kind: EventKind, hit: Hit, data: dict[str, object] | None = None) -> Event:
    """Builds an event of a hit: the source is the cause, the target the subject."""
    return Event(kind, hit.source, hit.target, data or {}, hit.snapshot())


@dataclass(frozen=True)
class StartHit:
    """Phase 1 of a hit: the defensive roll.

    Attributes:
        source: Id of the unit that makes the hit.
        target: Id of the unit that receives it.
        skill: Id of the skill the hit comes from.
        effect: The damage to do.
        tags: Labels of the hit: `("reaction",)` for one made by a reaction.
    """

    source: str
    target: str
    skill: str
    effect: DamageEffect
    tags: tuple[str, ...]

    def apply(self, state: BattleState) -> Applied:
        """Creates the hit, draws its numbers and decides whether it is dodged.

        The two chances are read (critical first, then dodge, which knows
        whether the hit is critical) and stored on the hit.

        Args:
            state: The battle.

        Returns:
            Nothing if the target does not fight (no number is used, no number
            is drawn). Else, for a dodged hit, the `hit_evaded` event and the
            child `ConcludeHit` (`evaded`); for any other, no event and the
            child `AnnounceHit`.
        """
        target = state.units[self.target]
        if not target.fighting:
            return Applied()
        number = state.new_number()
        dodge = state.dice.percent()
        roll = state.dice.damage_roll()
        crit = state.dice.percent()
        hit = Hit(
            number=number,
            source=self.source,
            target=self.target,
            skill=self.skill,
            effect=self.effect,
            tags=self.tags,
            direction=_direction(state, self.source, self.target),
            dodge=dodge,
            roll=roll,
            crit=crit,
            critical=False,
            reductions=[],
        )
        state.hits[number] = hit
        hit.crit_chance = stat(
            state, self.source, "crit_chance", other=self.target, hit=hit.snapshot()
        )
        hit.critical = crit < hit.crit_chance
        hit.dodge_chance = stat(
            state, self.target, "dodge_chance", other=self.source, hit=hit.snapshot()
        )
        if dodge < hit.dodge_chance:
            event = _event(EventKind.HIT_EVADED, hit)
            return Applied((event,), (ConcludeHit(number, "evaded"),))
        return Applied(children=(AnnounceHit(number),))


@dataclass(frozen=True)
class AnnounceHit:
    """Phase 2 of a hit: the announcement, which reactions can change it.

    Attributes:
        number: Number of the hit.
    """

    number: int

    def apply(self, state: BattleState) -> Applied:
        """Announces the hit.

        Args:
            state: The battle.

        Returns:
            The `hit_incoming` event, and the child `HitDamage`.
        """
        event = _event(EventKind.HIT_INCOMING, state.hits[self.number])
        return Applied((event,), (HitDamage(self.number),))


@dataclass(frozen=True)
class HitDamage:
    """Phase 3 of a hit: the damage, as the reactions to the announcement left it.

    Attributes:
        number: Number of the hit.
    """

    number: int

    def apply(self, state: BattleState) -> Applied:
        """Deals the damage of the hit, unless it was canceled or has no target.

        Args:
            state: The battle.

        Returns:
            For a target that does not fight, the child `ConcludeHit`
            (`missed`) and nothing else. For a canceled hit, the
            `hit_absorbed` event and the child `ConcludeHit` (`absorbed`).
            Otherwise what `deal_damage` gives (the `damage` event with the
            hit, and the `KnockOut` of the target if it has no hit points
            left) followed by the child `ConcludeHit` (`landed`).
        """
        hit = state.hits[self.number]
        if not state.units[hit.target].fighting:
            return Applied(children=(ConcludeHit(self.number, "missed"),))
        if hit.canceled:
            event = _event(EventKind.HIT_ABSORBED, hit)
            return Applied((event,), (ConcludeHit(self.number, "absorbed"),))
        result = hit_damage(state, hit)
        dealt = deal_damage(state, hit.target, hit.source, result, hit.snapshot())
        return Applied(
            dealt.events, (*dealt.children, ConcludeHit(self.number, "landed"))
        )


@dataclass(frozen=True)
class ConcludeHit:
    """Phase 4 of a hit: the conclusion.

    Attributes:
        number: Number of the hit.
        outcome: How it ended: `evaded`, `absorbed`, `missed` or `landed`.
    """

    number: int
    outcome: str

    def apply(self, state: BattleState) -> Applied:
        """Takes the hit out of the ones in progress and announces how it ended.

        Args:
            state: The battle.

        Returns:
            The `hit_concluded` event, with `outcome` in its data.
        """
        hit = state.hits.pop(self.number)
        return Applied(
            (_event(EventKind.HIT_CONCLUDED, hit, {"outcome": self.outcome}),)
        )


def _hit_in_progress(state: BattleState, call: Call) -> Hit | None:
    """Finds the hit that the event a reaction answers belongs to.

    Args:
        state: The battle.
        call: The call of an effect of a reaction.

    Returns:
        The hit, if the event has one and it is still in progress; else None.
    """
    if call.event is None or call.event.hit is None:
        return None
    return state.hits.get(call.event.hit.id)


@handles("reduce_hit")
def reduce_hit(state: BattleState, effect: ReduceHitEffect, call: Call) -> Applied:
    """Reduces the hit that the event the reaction answers belongs to.

    The percentage is added to the reductions of the hit; `hit_damage` applies
    them all at once. Nothing happens if the hit has concluded already, or the
    event has no hit.

    Args:
        state: The battle.
        effect: The percentage to take off the damage.
        call: Who it acts for; its event names the hit.

    Returns:
        Nothing: the change is to the hit, and no event reports it.
    """
    hit = _hit_in_progress(state, call)
    if hit is not None:
        hit.reductions.append(effect.percent)
    return Applied()


@handles("cancel_hit")
def cancel_hit(state: BattleState, effect: CancelHitEffect, call: Call) -> Applied:
    """Cancels the hit that the event the reaction answers belongs to.

    A canceled hit does no damage and concludes as `absorbed`, whatever else
    reactions did to it. Nothing happens if the hit has concluded already, or
    the event has no hit.

    Args:
        state: The battle.
        effect: The effect, which has no fields.
        call: Who it acts for; its event names the hit.

    Returns:
        Nothing: the change is to the hit, and no event reports it.
    """
    hit = _hit_in_progress(state, call)
    if hit is not None:
        hit.canceled = True
    return Applied()


@handles("damage")
def damage(state: BattleState, effect: DamageEffect, call: Call) -> Applied:
    """Damages the recipient: a hit inside a skill, indirect damage anywhere else.

    Args:
        state: The battle.
        effect: The damage.
        call: Who it acts for and on; `source` is the unit whose attack a
            power reads and the cause of the events. The effect is a hit if
            the call has a `skill`, made by a reaction if it has
            `from_reaction`.

    Returns:
        For a hit, the child `StartHit` and nothing else: it decides by itself
        what a target that does not fight means. For indirect damage, no dodge
        and no roll: the result of `deal_damage`, or for a recipient that
        does not fight the `effect_skipped` event (reason `not_fighting`).
    """
    unit = recipient_unit(state, call)
    if call.skill is not None:
        assert call.source is not None, "a hit comes from a unit"
        tags = ("reaction",) if call.from_reaction else ()
        return Applied(
            children=(StartHit(call.source, unit.id, call.skill, effect, tags),)
        )
    if not unit.fighting:
        return skipped(effect, call, "not_fighting")
    result = indirect_damage(state, effect, unit.id, call.source)
    return deal_damage(state, unit.id, call.source, result, None)
