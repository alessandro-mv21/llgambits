"""`Do`: an effect written in a file, with what decides whether it acts."""

from dataclasses import dataclass

from src.engine.conditions import Context, holds
from src.engine.defs.conditions import Condition
from src.engine.defs.effects import NO_RECIPIENT, EffectDef
from src.engine.effects.base import HANDLERS, Applied, Call, recipient_unit, skipped
from src.engine.state import BattleState

NEEDS_FIGHTING_RECIPIENT = frozenset(
    {
        "lose_hp",
        "heal",
        "apply_status",
        "remove_status",
        "remove_charges",
        "gain_resource",
        "lose_resource",
        "set_resource",
        "delay_turn",
        "advance_turn",
        "extra_turn",
        "cancel_charging",
    }
)
"""Types of the effects that do nothing to a unit that does not fight.

`damage` is not among them: in a skill it opens a hit, which decides by itself
what a target that does not fight means."""


@dataclass(frozen=True)
class Do:
    """An effect of a skill, a reaction or the direction, for one recipient.

    Attributes:
        effect: What to do.
        call: Who it acts for and on.
        condition: What has to hold for the effect to act, if anything.
        chance: Percent chance of acting; None for an effect that needs no
            roll.
    """

    effect: EffectDef
    call: Call
    condition: Condition | None = None
    chance: int | None = None

    def apply(self, state: BattleState) -> Applied:
        """Acts, unless the chance, the condition or the recipient forbid it.

        The roll for the chance is drawn first and always, even if the
        condition fails or there is no recipient, so that changing a condition
        never changes the rolls that follow. The effect acts only if the roll
        is below the chance. The reasons for not acting are
        given in this order: the condition, then the chance, then a missing
        recipient, then a recipient that does not fight (for the types in
        `NEEDS_FIGHTING_RECIPIENT`). Not acting emits an `effect_skipped`
        event.

        The condition is asked with this call as "I", the recipient as "the
        other" (if it is a unit), and the event and hit of the call.

        Args:
            state: The battle.

        Returns:
            The result of the handler of the type of the effect, or the event
            that says why the effect did nothing.
        """
        call = self.call
        missed = self.chance is not None and state.dice.percent() >= self.chance
        other = call.recipient if isinstance(call.recipient, str) else None
        context = Context(call.me, other, call.event, call.hit)
        if self.condition is not None and not holds(state, self.condition, context):
            return skipped(self.effect, call, "condition")
        if missed:
            return skipped(self.effect, call, "chance")
        if call.recipient is None and self.effect.type not in NO_RECIPIENT:
            return skipped(self.effect, call, "no_recipient")
        if (
            self.effect.type in NEEDS_FIGHTING_RECIPIENT
            and not recipient_unit(state, call).fighting
        ):
            return skipped(self.effect, call, "not_fighting")
        return HANDLERS[self.effect.type](state, self.effect, call)
