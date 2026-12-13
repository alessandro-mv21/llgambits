"""Using a skill: turning toward the aim, paying, announcing and doing its effects.

Every use of a skill, whether it comes from a command, from a reaction or from
a charge that resolves, goes through the same steps. This module holds the two
effects that carry them out; the validation (step 1) belongs to whoever asks
for the use (`commands.validate` for a command):

    UseSkill -> AnnounceSkill -> Do, Do, ... (one for each effect and recipient)

1. `UseSkill` turns the unit toward the aimed cell (`unit_turned`, reason
   `skill`, only if the facing changes; nothing without a grid, or for a skill
   aimed at the cell of its user).
2. As a command only, `UseSkill` pays the costs, one `resource_changed` (reason
   `cost`, no cause) for each cost in the order of the skill, and spends the
   action unless the skill is free. A use that is not a command (a reaction's)
   pays nothing and spends nothing.
3. `AnnounceSkill` works out the recipients now and announces the skill
   (`skill_used`). They are fixed here: a recipient that is knocked out before
   its effect is still in the announcement, and each effect decides what to do
   with it. The reactions to the announcement come before every effect. If the
   user no longer fights by now (the reactions to its turning or to its costs
   knocked it out, or made it leave), nothing is announced and no effect
   happens; the costs stay paid and the action stays spent.
4. The effects come one entry at a time, in the order of the skill, and each
   entry one recipient at a time, in the order `skill_targets` gives. Each is a
   `Do` whose call has the user as "I" and as the source of the effect.

So costs are spent before the announcement: whoever reacts to it sees the
resources already paid, and no reaction can make the cost unpayable.

Example: Ramza (2 AP) stands on (2, 1) facing right. *Fire* costs 2 AP, reaches
3 cells, covers a single cell and hurts enemies; the Goblin stands on (2, 3).
The command `skill fire aim (2, 3)` produces, in this order:

1. `unit_turned`, Ramza, `right` to `down`, reason `skill`;
2. `resource_changed`, Ramza, `ap` from 2 to 0, reason `cost`;
3. `skill_used`, cause Ramza, skill `fire`, aim (2, 3), recipients `[goblin]`;
4. whatever the reactions to those events do;
5. the damage of *Fire* on the Goblin, which a `Do` applies.

Ramza's turn now has `acted` set: he cannot use another skill that is not free
this turn, but he can still move and use a free one.

Had a reaction to the `unit_turned` of step 1 taken Ramza to 0 HP, the log would
go on with `hp_lost` and `knocked_out`, with no `skill_used` and no damage to
the Goblin: his 2 AP stay spent and `acted` stays set. A *free* skill (say one
that costs 1 MP) knocked out the same way leaves `acted` as it was. Knocked
out by a reaction to `skill_used` instead, Ramza has already announced: the
effects still happen, on the recipients fixed in the announcement.
"""

from dataclasses import dataclass

from src.engine.defs.base import Cell
from src.engine.defs.content import Cost
from src.engine.effects.base import Applied, Call
from src.engine.effects.do import Do
from src.engine.effects.resources import set_resource_value
from src.engine.events import Event, EventKind
from src.engine.space import facing_toward
from src.engine.state import BattleState
from src.engine.targeting import Aim, recipients_of, skill_targets


def _pay(state: BattleState, unit_id: str, costs: list[Cost]) -> list[Event]:
    """Takes the costs of a skill from a unit, in order.

    Args:
        state: The battle.
        unit_id: Id of the unit, which has enough of every resource.
        costs: The costs of the skill.

    Returns:
        The `resource_changed` events (reason `cost`), one for each cost.
    """
    events = []
    for cost in costs:
        held = state.units[unit_id].resources[cost.resource]
        events += set_resource_value(
            state, unit_id, cost.resource, held.value - cost.amount, "cost", None
        )
    return events


@dataclass(frozen=True)
class UseSkill:
    """A unit uses a skill: it turns toward the aim, pays, and announces.

    Attributes:
        unit: Id of the unit that uses the skill.
        skill: Id of the skill.
        aim: What it is aimed at: a cell, a unit id (without a grid) or
            nothing; as `targeting` defines it.
        command: Whether a command of the unit in turn asks for it, which pays
            the costs and spends the action. A reaction uses a skill for free.
        from_reaction: Whether a reaction asks for it.
    """

    unit: str
    skill: str
    aim: Aim
    command: bool
    from_reaction: bool = False

    def apply(self, state: BattleState) -> Applied:
        """Turns the unit, and as a command pays the costs and spends the action.

        The use is already known to be legal, and the unit fights. The events
        come in this order: the turn, then the payments.
        The reactions to them see the unit turned, the costs paid and the
        action spent.

        Args:
            state: The battle, with a turn being played for a command.

        Returns:
            The `unit_turned` event (reason `skill`) if the aim is a cell and
            the facing changes, and one `resource_changed` event (reason
            `cost`) for each cost that changes a value, for a command. The
            child is the announcement of the skill.
        """
        unit = state.units[self.unit]
        definition = state.catalog.skills[self.skill]
        events = []
        if isinstance(self.aim, tuple):
            assert unit.position is not None, "a unit that fights is on a cell"
            facing = facing_toward(unit.position, self.aim, unit.facing)
            if facing is not None and facing != unit.facing:
                data = {"before": unit.facing, "after": facing, "reason": "skill"}
                events.append(Event(EventKind.UNIT_TURNED, subject=unit.id, data=data))
                unit.facing = facing
        if self.command:
            events += _pay(state, unit.id, definition.costs)
            if not definition.free:
                assert state.turn is not None, "a command is given during a turn"
                state.turn.acted = True
        child = AnnounceSkill(
            self.unit, self.skill, self.aim, self.from_reaction, False
        )
        return Applied(events=tuple(events), children=(child,))


@dataclass(frozen=True)
class AnnounceSkill:
    """The use of a skill is announced and its effects follow.

    Attributes:
        unit: Id of the unit that uses the skill.
        skill: Id of the skill.
        aim: What it is aimed at.
        from_reaction: Whether a reaction asked for the use.
        from_charge: Whether the skill was charged and is resolving now.
    """

    unit: str
    skill: str
    aim: Aim
    from_reaction: bool
    from_charge: bool

    def apply(self, state: BattleState) -> Applied:
        """Fixes the recipients as things stand now, announces and queues the effects.

        Nothing happens if the user no longer fights: the reactions to the
        events of `UseSkill` run before this effect and may have knocked it
        out or taken it off the field.

        Args:
            state: The battle.

        Returns:
            Nothing if the user does not fight. Else the `skill_used` event (cause the unit; `aim` is the cell or null,
            `target` the unit or null, `recipients` the units of every effect,
            each once, in the order they first appear); as children, a `Do` for
            every recipient of every effect of the skill, entry after entry,
            whether the recipient is a unit or a cell.
        """
        if not state.units[self.unit].fighting:
            return Applied()
        definition = state.catalog.skills[self.skill]
        targets = skill_targets(state, self.unit, self.skill, self.aim)
        data = {
            "skill": self.skill,
            "aim": self.aim if isinstance(self.aim, tuple) else None,
            "target": self.aim if isinstance(self.aim, str) else None,
            "recipients": recipients_of(targets),
            "from_reaction": self.from_reaction,
            "from_charge": self.from_charge,
        }
        children: list[Do] = []
        for entry, found in zip(definition.effects, targets, strict=True):
            recipients: tuple[str | Cell, ...] = (*found.units, *found.cells)
            for recipient in recipients:
                call = Call(
                    me=self.unit,
                    source=self.unit,
                    recipient=recipient,
                    skill=self.skill,
                    from_reaction=self.from_reaction,
                )
                children.append(Do(entry.effect, call, entry.if_, entry.chance))
        event = Event(EventKind.SKILL_USED, cause=self.unit, data=data)
        return Applied(events=(event,), children=tuple(children))
