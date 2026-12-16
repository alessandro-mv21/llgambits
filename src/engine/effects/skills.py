"""Using a skill: turning toward the aim, paying, announcing and doing its effects.

Every use of a skill, whether it comes from a command, from a reaction or from
a charge that resolves, goes through the same steps. This module holds the
effects that carry them out (`UseSkill`, `StartCharge`, `ResolveCharge` and
`AnnounceSkill`) and the handler of `use_skill`; the validation (step 1) belongs
to whoever asks for the use (`commands.validate` for a command):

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

A skill with a `charge_speed` is charged: steps 1 and 2 happen at once, but
instead of announcing, `StartCharge` puts a charge on the timeline (readiness 0,
the speed of the skill, whatever the speed of its user) and logs
`charge_started`, with the cell or unit aimed at and `wait`, the time it needs
to be ready (`ceil(1000 / charge_speed)`: 20 for a speed of 50). When the charge
is ready the timeline takes it out and `ResolveCharge` goes to steps 3 and 4:
the user does not turn again and pays nothing, the recipients are worked out
then on the aimed cell, the reach is not checked again, and `skill_used` has
`from_charge` true. Whoever stood on the cell when the charge began and has
moved away is not hit; a unit that has come is.

Example: Ali (on (0, 0)) charges *Meteor* (speed 50, 100 power) at (3, 0) where
the Boss stands. The log has `charge_started` (wait 20) and no `skill_used`. The
Boss steps to (3, 1) before the charge is ready. When it is, `skill_used` has
`recipients` empty, `from_charge` true and no `damage` follows. If Ali had gone
KO meanwhile the charge would have been canceled at once (`charge_canceled`,
reason `ko`), and with it everything above.

A reaction starts such a use with the effect `use_skill` (`use_skill` below):
the unit that is "I" for the reaction uses the skill, aimed at the recipient of
the effect, and the validation of step 1 is only that the unit fights and the
aim is in reach. It is how a counterattack is written: a reaction to a hit
concluded on the bearer, with the effect "use *Attack* on the other". The hit
that comes out carries the tag `reaction`, so that a condition can keep a
counterattack from provoking another, and rule 3 of the reactions (a reaction
does not answer what descends from itself) stops the rest.

Example: Ramza and Wiegraf both have that counter, Ramza on (2, 1) and Wiegraf
on (2, 2), and *Attack* reaches 1 cell. Ramza hits Wiegraf, and Wiegraf's counter
fires: the log goes on with Wiegraf's `skill_used` (aim (2, 1), `from_reaction`
true) and his hit on Ramza. Ramza's counter, a reaction to that hit, fires in
turn and hits Wiegraf, and Wiegraf's counter would be the next: it descends
from itself, so `reaction_blocked` reports it and the chain ends there.

A charged skill that a reaction uses starts a charge in the same way, and keeps
being a reaction's when it resolves: its `skill_used` has `from_reaction` true
and its hits carry the tag `reaction`.
"""

from dataclasses import dataclass

from src.engine.defs.base import Cell
from src.engine.defs.content import Cost
from src.engine.defs.effects import UseSkillEffect
from src.engine.effects.base import Applied, Call, handles, recipient_unit, skipped
from src.engine.effects.do import Do
from src.engine.effects.resources import set_resource_value
from src.engine.events import Event, EventKind
from src.engine.space import facing_toward
from src.engine.state import BattleState, ChargeEntry
from src.engine.targeting import (
    Aim,
    in_reach,
    on_the_board,
    recipients_of,
    skill_targets,
    split_aim,
)
from src.engine.timeline import wait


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
    """A unit uses a skill: it turns toward the aim, pays, and announces or charges.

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
            child is the announcement of the skill, or the start of a charge
            if the skill has a `charge_speed`.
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
        child: StartCharge | AnnounceSkill
        if definition.charge_speed is None:
            child = AnnounceSkill(
                self.unit, self.skill, self.aim, self.from_reaction, False
            )
        else:
            child = StartCharge(self.unit, self.skill, self.aim, self.from_reaction)
        return Applied(events=tuple(events), children=(child,))


@dataclass(frozen=True)
class StartCharge:
    """A unit begins to charge a skill: its entry joins the timeline.

    Attributes:
        unit: Id of the unit that charges the skill.
        skill: Id of the skill, which has a `charge_speed`.
        aim: What it is aimed at.
        from_reaction: Whether a reaction asked for the use.
    """

    unit: str
    skill: str
    aim: Aim
    from_reaction: bool = False

    def apply(self, state: BattleState) -> Applied:
        """Adds the charge to the timeline, with readiness 0.

        Nothing happens if the user no longer fights (the reactions to the
        events of `UseSkill` run before this effect and may have knocked it
        out or taken it off the field, and its charges were canceled then).

        Args:
            state: The battle.

        Returns:
            Nothing if the user does not fight. Else the `charge_started`
            event (cause the unit; `charge` is the number of the entry, `aim`
            the cell or null, `target` the unit or null, `wait` the time the
            charge needs to be ready, `ceil(1000 / charge_speed)`).
        """
        if not state.units[self.unit].fighting:
            return Applied()
        speed = state.catalog.skills[self.skill].charge_speed
        assert speed is not None, "only a skill with a charge speed is charged"
        waiting = wait(0, speed)
        cell, target = split_aim(self.aim)
        number = state.new_number()
        state.timeline.charges.append(
            ChargeEntry(
                number,
                self.unit,
                self.skill,
                cell,
                target,
                speed,
                0,
                self.from_reaction,
            )
        )
        data = {
            "charge": number,
            "skill": self.skill,
            "aim": cell,
            "target": target,
            "wait": waiting,
        }
        return Applied(events=(Event(EventKind.CHARGE_STARTED, self.unit, data=data),))


@dataclass(frozen=True)
class ResolveCharge:
    """A charge that is ready, already out of the timeline, is announced.

    Attributes:
        entry: The charge.
    """

    entry: ChargeEntry

    def apply(self, state: BattleState) -> Applied:
        """Announces the charged skill, with the recipients as they are now.

        The user does not turn and pays nothing again, and the reach is not
        checked: the skill is announced on the cell (or unit) chosen when the
        charge began, even if the user stands elsewhere now.

        Args:
            state: The battle.

        Returns:
            No events; as its child, the announcement of the skill, from a
            charge (and from a reaction if one started it).
        """
        entry = self.entry
        aim = entry.aim if entry.aim is not None else entry.target
        announce = AnnounceSkill(
            entry.unit, entry.skill, aim, entry.from_reaction, True
        )
        return Applied(children=(announce,))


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
        cell, target = split_aim(self.aim)
        data = {
            "skill": self.skill,
            "aim": cell,
            "target": target,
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


@handles("use_skill")
def use_skill(state: BattleState, effect: UseSkillEffect, call: Call) -> Applied:
    """Makes "I" of a reaction use a skill, aimed at the recipient.

    This is how a reaction counterattacks or ripostes. The skill need not be
    one the unit has, and the aim need not reach anyone: the use is announced
    all the same, with no recipients. It is not a command: it pays no cost and
    does not spend the action (`UseSkill` with `command` false), and the hits
    it makes carry the tag `reaction`.

    Where the skill is aimed depends on the skill. A skill with the `all` area
    is aimed at no one: with a grid it takes the cell of its user, without one
    it has no aim. Any other is aimed at the recipient, whether or not it still
    fights: a unit knocked out keeps its cell with a grid and is still on the
    board without one, so the skill is announced with no recipients unless it
    reaches the dead.

    The effect does nothing, and says why, for the first of these reasons that
    holds: the unit that uses the skill does not fight (`not_fighting`); a
    skill that is aimed at the recipient and a recipient that is off the board
    (`no_recipient`: with no cell with a grid, exited or in the reserve
    without one); the aim is not in reach (`out_of_reach`), which is the
    distance and `vertical_range` of the skill, and only with a grid.

    Example: Wiegraf (on (2, 2)) has a counter, "use *Attack* (reach 1) on the
    other". Ramza hits him with *Bow* (reach 3) from (2, 0), and Wiegraf
    reacts: the aim is Ramza's cell, two steps away, so *Attack* is out of
    reach and the counter does nothing (`effect_skipped`, `out_of_reach`). From
    (2, 1) it is one step away, and Wiegraf turns toward Ramza and hits him.

    Args:
        state: The battle.
        effect: The effect.
        call: Who it acts for and on: `me` is who uses the skill, the
            recipient is who it is aimed at.

    Returns:
        The `effect_skipped` event if it does nothing; else, as its child, the
        `UseSkill` of `me` with the aim, not a command and from a reaction.
    """
    assert call.me is not None, "a reaction that uses a skill has a bearer"
    user = state.units[call.me]
    if not user.fighting:
        return skipped(effect, call, "not_fighting")
    aim: Aim
    if state.catalog.skills[effect.skill].area.shape == "all":
        aim = user.position
    else:
        recipient = recipient_unit(state, call)
        if state.grid is None:
            if not on_the_board(recipient):
                return skipped(effect, call, "no_recipient")
            aim = recipient.id
        elif recipient.position is None:
            return skipped(effect, call, "no_recipient")
        else:
            aim = recipient.position
    if not in_reach(state, user.id, effect.skill, aim):
        return skipped(effect, call, "out_of_reach")
    return Applied(children=(UseSkill(user.id, effect.skill, aim, False, True),))
