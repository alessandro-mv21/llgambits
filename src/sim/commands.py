"""Actions: the commands a unit can issue on its turn.

A command is validated against the state, then resolved into the effects that
carry it out. Neither step modifies the state.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import final

from src.sim.board import BoardPosition, distance
from src.sim.damage import DamageKind
from src.sim.effects import (
    Effect,
    EndTurnEffect,
    MoveEffect,
    SpendActionEffect,
    SpendAPEffect,
    SpendMoveEffect,
    cell_effects_from_def,
    effects_from_def,
)
from src.sim.modifiers import Stat
from src.sim.skills import CellEffectDef, EffectRecipient, SkillDef
from src.sim.state import BattleState
from src.sim.targeting import (
    aim_affects_something,
    candidate_aims,
    free_area_cells,
    path_cost,
    recipients,
    shortest_path,
    valid_aims,
)


class IllegalCommandError(ValueError):
    """A command cannot be executed in the current battle state."""


@dataclass(frozen=True, kw_only=True)
class Command(ABC):
    """Base class of every command.

    Attributes:
        actor_id: ID of the unit issuing the command.
    """

    actor_id: str

    @final
    def is_legal(self, state: BattleState) -> bool:
        """Tell whether the command could be executed now.

        Args:
            state: The battle state; not modified.

        Returns:
            True if validate would not raise.
        """
        try:
            self.validate(state)
        except IllegalCommandError:
            return False
        return True

    @final
    def validate(self, state: BattleState) -> None:
        """Check that the command can be executed now, without modifying the state.

        The battle must not be over, and the actor must exist and be the unit
        whose turn it is; then the rules of the specific command apply.

        Args:
            state: The battle state.

        Raises:
            IllegalCommandError: If any rule is violated; the message says which.
        """
        if state.is_over:
            raise IllegalCommandError("The battle is over.")
        if self.actor_id not in state.units:
            raise IllegalCommandError(f"Unknown unit: {self.actor_id}.")
        if self.actor_id != state.turn_state.unit_id:
            raise IllegalCommandError(
                f"It is {state.turn_state.unit_id}'s turn, not {self.actor_id}'s."
            )
        self._validate(state)

    @abstractmethod
    def _validate(self, state: BattleState) -> None:
        """Check the rules specific to this command.

        Called by validate after the shared rules have passed.

        Args:
            state: The battle state; not modified.

        Raises:
            IllegalCommandError: If a rule of this command is violated.
        """

    @abstractmethod
    def resolve(self, state: BattleState) -> list[Effect]:
        """Build the effects that carry out the command.

        Only meaningful after validate has passed on the same state.

        Args:
            state: The battle state; not modified.

        Returns:
            The effects to apply, in order.
        """


@dataclass(frozen=True, kw_only=True)
class MoveCommand(Command):
    """Move the actor along a path, spending the turn's move.

    Attributes:
        path: The cells the actor enters, in order: the first is next to its
            current cell, the last is the destination.
    """

    path: tuple[BoardPosition, ...]

    @classmethod
    def to(
        cls, state: BattleState, actor_id: str, destination: BoardPosition
    ) -> MoveCommand:
        """Build the command that moves a unit to a cell by the cheapest path.

        Args:
            state: The battle state.
            actor_id: ID of the unit to move.
            destination: The cell to reach.

        Returns:
            The command along targeting.shortest_path. If no path exists, its
            path is the destination alone, so validation reports why. Its
            legality is not checked.
        """
        path = shortest_path(state, actor_id, destination)
        return cls(actor_id=actor_id, path=path or (destination,))

    @property
    def destination(self) -> BoardPosition:
        """The last cell of the path.

        Raises:
            IndexError: If the path is empty.
        """
        return self.path[-1]

    def _validate(self, state: BattleState) -> None:
        """Check the move is still available and the path can be walked.

        The destination is checked first, with one message per problem; then
        every step must enter a free cell next to the previous one, without
        coming back to a cell already left, and the path's cost (see
        targeting.path_cost) must fit in the actor's effective
        MOVEMENT_RANGE.

        Raises:
            IllegalCommandError: If the actor has already moved this turn, the
                path is empty, its destination is outside the board, the
                actor's cell, an obstacle or occupied, a step is not next to
                the previous cell or enters a cell outside the board, an
                obstacle, an occupied or an already visited cell, or the path
                costs more than the movement range.
        """
        if state.turn_state.has_moved:
            raise IllegalCommandError(f"{self.actor_id} has already moved this turn.")
        if not self.path:
            raise IllegalCommandError("The path is empty.")
        unit = state.unit(self.actor_id)
        if not state.board.in_bounds(self.destination):
            raise IllegalCommandError("Destination is outside the board.")
        if self.destination == unit.position:
            raise IllegalCommandError("Destination is the unit's current position.")
        if state.board.is_blocked(self.destination):
            raise IllegalCommandError("Destination is an obstacle.")
        if state.unit_at(self.destination) is not None:
            raise IllegalCommandError("Destination is occupied by another unit.")

        previous = unit.position
        visited = {previous}
        for cell in self.path:
            where = f"({cell.x}, {cell.y})"
            if distance(previous, cell) != 1:
                raise IllegalCommandError(
                    f"{where} is not next to ({previous.x}, {previous.y}): "
                    "no path reaches the destination."
                )
            if cell in visited:
                raise IllegalCommandError(f"The path enters {where} twice.")
            if not state.board.in_bounds(cell):
                raise IllegalCommandError(f"The path leaves the board at {where}.")
            if state.board.is_blocked(cell):
                raise IllegalCommandError(f"The path crosses an obstacle at {where}.")
            if state.unit_at(cell) is not None:
                raise IllegalCommandError(f"The path crosses a unit at {where}.")
            visited.add(cell)
            previous = cell

        movement_range = unit.stat(Stat.MOVEMENT_RANGE)
        cost = path_cost(state, self.path)
        if cost > movement_range:
            raise IllegalCommandError(
                f"The path costs {cost} movement, but {self.actor_id} "
                f"has {movement_range}."
            )

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return a MoveEffect per step of the path, then a SpendMoveEffect."""
        effects: list[Effect] = [
            MoveEffect(unit_id=self.actor_id, destination=cell) for cell in self.path
        ]
        effects.append(SpendMoveEffect(unit_id=self.actor_id))
        return effects


def skill_use_effects(
    skill: SkillDef,
    actor_id: str,
    recipient_ids: list[str],
    cells: list[BoardPosition],
) -> list[Effect]:
    """Build every effect of one use of a skill.

    Each effect of the skill is applied to all its targets before the next
    effect starts: a cell effect (see CellEffectDef) to every cell, an effect
    whose recipient is SELF to the user once, any other effect to every
    recipient.

    Args:
        skill: The skill being used.
        actor_id: ID of the unit using it.
        recipient_ids: IDs of the units the skill affects, in order.
        cells: The cells of the skill's area that are not obstacles, in
            order.

    Returns:
        For each definition in the skill's order, its effects on each cell
        or recipient in order, or on the user; then a SpendAPEffect if the skill costs any
        action points, and a SpendActionEffect.
    """
    effects: list[Effect] = []
    for effect_def in skill.effects:
        if isinstance(effect_def, CellEffectDef):
            for cell in cells:
                effects.extend(cell_effects_from_def(effect_def, actor_id, cell))
        else:
            targets = (
                [actor_id]
                if effect_def.recipient == EffectRecipient.SELF
                else recipient_ids
            )
            for target_id in targets:
                effects.extend(
                    effects_from_def(
                        effect_def,
                        actor_id,
                        target_id,
                        damage_kind=DamageKind.DIRECT,
                    )
                )
    if skill.cost_ap > 0:
        effects.append(SpendAPEffect(unit_id=actor_id, amount=skill.cost_ap))
    effects.append(SpendActionEffect(unit_id=actor_id))
    return effects


@dataclass(frozen=True, kw_only=True)
class UseSkillCommand(Command):
    """Use one of the actor's skills aimed at a cell, spending the turn's action.

    Attributes:
        skill_id: ID of a skill in the battle's catalog; the actor must have it
            in its skill_ids.
        target_position: The aimed cell; the skill's targeting rule decides
            whom it affects there.
    """

    skill_id: str
    target_position: BoardPosition

    @staticmethod
    def targets_in_range(
        state: BattleState, unit_id: str, skill_id: str
    ) -> list[BoardPosition]:
        """List the cells a unit could aim a skill at, ignoring turn resources.

        Args:
            state: The battle state.
            unit_id: ID of the unit using the skill.
            skill_id: ID of a skill in the battle's catalog.

        Returns:
            The valid aims of the skill; see targeting.valid_aims.

        Raises:
            KeyError: If the skill is not in the catalog.
        """
        skill = state.skills[skill_id]
        return valid_aims(
            state, unit_id, skill.targeting, has_cell_effects=skill.has_cell_effects
        )

    def skill(self, state: BattleState) -> SkillDef:
        """Return the skill from the battle's catalog.

        Args:
            state: The battle state.

        Returns:
            The skill definition to validate and resolve.

        Raises:
            IllegalCommandError: If the actor does not have the skill.
        """
        if self.skill_id not in state.unit(self.actor_id).skill_ids:
            raise IllegalCommandError(
                f"{self.actor_id} does not have the skill {self.skill_id}."
            )
        return state.skills[self.skill_id]

    def _validate(self, state: BattleState) -> None:
        """Check the command is available, the skill usable and the cell a valid aim.

        Raises:
            IllegalCommandError: If the actor has already acted this turn,
                does not have the skill or enough action points for it, or
                the cell is outside the board, out of the skill's range or
                a cell where the skill would affect nothing (see
                targeting.aim_affects_something).
        """
        if state.turn_state.has_acted:
            raise IllegalCommandError(
                f"{self.actor_id} has already used a skill this turn."
            )
        skill = self.skill(state)
        current_ap = state.unit(self.actor_id).current_ap
        if skill.cost_ap > current_ap:
            raise IllegalCommandError(
                f"{self.actor_id} has {current_ap} AP, "
                f"but {skill.id} costs {skill.cost_ap} AP."
            )
        cell = self.target_position
        if not state.board.in_bounds(cell):
            raise IllegalCommandError("Target cell is outside the board.")
        if cell not in candidate_aims(state, self.actor_id, skill.targeting):
            raise IllegalCommandError(
                f"({cell.x}, {cell.y}) is out of range for {skill.id}."
            )
        if not aim_affects_something(
            state,
            self.actor_id,
            skill.targeting,
            cell,
            has_cell_effects=skill.has_cell_effects,
        ):
            target = "no unit or cell" if skill.has_cell_effects else "no unit"
            raise IllegalCommandError(
                f"{skill.id} would affect {target} at ({cell.x}, {cell.y})."
            )

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return the skill's effects on its recipients and area cells, then its costs."""
        skill = self.skill(state)
        rule = skill.targeting
        recipient_ids = recipients(state, self.actor_id, rule, self.target_position)
        cells = free_area_cells(state, rule, self.target_position)
        return skill_use_effects(skill, self.actor_id, recipient_ids, cells)


@dataclass(frozen=True, kw_only=True)
class EndTurnCommand(Command):
    """End the actor's turn; always legal for the unit whose turn it is."""

    def _validate(self, state: BattleState) -> None:
        """Add no rules beyond the shared ones."""

    def resolve(self, state: BattleState) -> list[Effect]:
        """Return a single EndTurnEffect."""
        return [EndTurnEffect(unit_id=self.actor_id)]
