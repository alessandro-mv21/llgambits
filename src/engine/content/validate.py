"""Validation of what contents name and where they use it (level 3).

Level 1 and 2 look at one file by itself. Here the whole catalog is looked at:

- every id a content names exists: skills, passives, statuses, resources,
  elements, zones, unit models, and the units, variables and objectives of the
  scenario;
- each piece sits where it makes sense: no bearer or sides in the direction, the
  objectives or a zone without a source (they have no "I"); cause and subject
  only in reactions; the effects that only the direction can write only there;
  `use_skill` only where there is a bearer and `damage` by `power` only where
  there is a source; `reduce_hit` and `cancel_hit` only in reactions to
  `hit_incoming`; charges only on statuses that have them;
- every scenario is consistent: its units are merged with their models and have
  their place on the grid, the reserve comes with objectives, a battle without
  a grid has nothing that needs one.

A content that failed level 1 or 2 is not in the catalog, so naming it is
naming an unknown id. Passives, statuses, skills and zones are looked at once
by themselves and then again for each scenario that uses them, because what
they say about units, variables and the grid depends on the scenario; the same
error is never reported twice.

A status or a zone has a source when a unit gives or creates it, and none when
it comes from the direction, from the board or from a status or a zone that has
none. By themselves they are looked at as having one; each scenario that uses
them looks at them as it does use them, once for each of the two ways.
"""

from dataclasses import dataclass, field

from src.engine.catalog import KINDS, Catalog
from src.engine.content.errors import ContentError
from src.engine.content.refs import (
    Context,
    Node,
    Ref,
    join,
    node_refs,
    used_in,
    walk_content,
    walk_scenario,
)
from src.engine.content.units import merge_unit
from src.engine.defs.conditions import CountQ, ElevationDiffQ, RelationCond
from src.engine.defs.content import SkillDef
from src.engine.defs.effects import (
    DIRECTION_ONLY,
    ApplyStatusEffect,
    CancelHitEffect,
    CreateZoneEffect,
    DamageEffect,
    EnterEffect,
    GiveSkillEffect,
    ReactionEffectEntry,
    ReduceHitEffect,
    RemoveChargesEffect,
    SkillEffectEntry,
    UseSkillEffect,
)
from src.engine.defs.reactions import TriggerDef
from src.engine.defs.scenario import ScenarioDef

_SINGULAR = {
    "elements": "element",
    "resources": "resource",
    "statuses": "status",
    "passives": "passive",
    "skills": "skill",
    "zones": "zone",
    "units": "unit model",
}


def _needs_grid(skill: SkillDef) -> bool:
    """Tells whether a skill only makes sense on a grid.

    Args:
        skill: The skill.

    Returns:
        True if its area is a ball or a cross, or it creates a zone.
    """
    return skill.area.shape in ("ball", "cross") or any(
        isinstance(entry.effect, CreateZoneEffect) for entry in skill.effects
    )


@dataclass
class _Pass:
    """Checks the nodes of one file, looking at one scenario or at none.

    Attributes:
        catalog: Where ids are looked up.
        path: File being checked.
        scenario: Scenario that uses the file, or being checked. With none,
            what depends on a scenario is left out.
        errors: Where the problems found are added.
    """

    catalog: Catalog
    path: str
    scenario: ScenarioDef | None
    errors: list[ContentError] = field(default_factory=list)

    def error(self, where: str, reason: str) -> None:
        """Adds a problem of the file being checked.

        Args:
            where: Path of the field.
            reason: What is wrong.
        """
        self.errors.append(ContentError(self.path, where, reason))

    def _has_no_grid(self) -> bool:
        """Tells whether the scenario being looked at has no grid."""
        return self.scenario is not None and self.scenario.board is None

    def _no_grid(self, what: str) -> str:
        """Writes the reason of something that needs the grid the scenario lacks.

        Args:
            what: What needs the grid, such as `a cell`.

        Returns:
            The reason.
        """
        assert self.scenario is not None
        return f'{what} needs a grid, and scenario "{self.scenario.id}" has none'

    def _needs_bearer(self, where: str, what: str, ctx: Context) -> None:
        """Reports something that needs a bearer where there is none.

        Args:
            where: Path of the field.
            what: What needs it, such as `sides`.
            ctx: Context it is in.
        """
        self.error(where, f"{what} needs a bearer, and {ctx.label} has none")

    def nodes(self, nodes: list[Node]) -> None:
        """Checks every node.

        Args:
            nodes: The nodes of a file.
        """
        for node in nodes:
            for ref in node_refs(node):
                self._ref(ref, node.ctx)
            self._rules(node)

    def _ref(self, ref: Ref, ctx: Context) -> None:
        """Checks that an id exists and that its context allows naming it.

        Args:
            ref: The reference.
            ctx: Context it is in.
        """
        if ref.kind in KINDS:
            if ref.id not in getattr(self.catalog, ref.kind):
                self.error(ref.field, f'unknown {_SINGULAR[ref.kind]} "{ref.id}"')
        elif ref.kind == "who":
            self._who(ref, ctx)
        elif self.scenario is not None:
            self._in_scenario(ref)

    def _who(self, ref: Ref, ctx: Context) -> None:
        """Checks a unit named by role or by id.

        Args:
            ref: The reference.
            ctx: Context it is in.
        """
        name = ref.id
        if name == "bearer":
            if not ctx.bearer:
                self._needs_bearer(ref.field, '"bearer"', ctx)
        elif name == "other":
            if not ctx.other:
                self.error(
                    ref.field, f'"other" needs an event, and {ctx.label} has none'
                )
        elif name in ("cause", "subject"):
            if not ctx.events:
                self.error(
                    ref.field, f'"{name}" is only in reactions, not in {ctx.label}'
                )
        elif self.scenario is not None:
            self._in_scenario(ref)

    def _in_scenario(self, ref: Ref) -> None:
        """Checks that a unit, a variable or an objective is the scenario's.

        Args:
            ref: The reference, of kind `who`, `unit`, `variables` or
                `objectives`.
        """
        scenario = self.scenario
        assert scenario is not None
        if ref.kind in ("who", "unit"):
            names = {unit.id for unit in (*scenario.units, *scenario.reserve)}
            what = "unit"
        elif ref.kind == "variables":
            names, what = set(scenario.variables), "variable"
        else:
            names, what = {goal.id for goal in scenario.objectives}, "objective"
        if ref.id not in names:
            self.error(
                ref.field, f'unknown {what} "{ref.id}" in scenario "{scenario.id}"'
            )

    def _rules(self, node: Node) -> None:
        """Applies the rules that depend on the kind of node.

        Args:
            node: The node.
        """
        value, field, ctx = node.value, node.field, node.ctx
        if isinstance(value, CountQ):
            if value.sides is not None and not ctx.bearer:
                self._needs_bearer(join(field, "sides"), "sides", ctx)
            if value.cells is not None and self._has_no_grid():
                self.error(join(field, "cells"), self._no_grid("counting by cells"))
        elif isinstance(value, ElevationDiffQ):
            if not ctx.bearer:
                self._needs_bearer(join(field, "quantity"), "elevation_diff", ctx)
        elif isinstance(value, RelationCond):
            if not ctx.bearer:
                self._needs_bearer(join(field, "relation"), "relation", ctx)
        elif isinstance(value, TriggerDef):
            self._trigger(field, value, ctx)
        elif isinstance(value, SkillEffectEntry | ReactionEffectEntry):
            self._effect(join(field, "effect"), value.effect, ctx)

    def _trigger(self, field: str, trigger: TriggerDef, ctx: Context) -> None:
        """Checks that a trigger asks nothing of a bearer that is not there.

        A role is not asked of the bearer but of the unit an event names: for a
        zone it is the unit on its cell, which a zone placed without a source
        can use as well. Only the direction of the battle, with neither a unit
        nor a cell, cannot have one.

        Args:
            field: Path of the trigger.
            trigger: The trigger.
            ctx: Context it is in.
        """
        if ctx.bearer:
            return
        if trigger.role != "any" and ctx.direction:
            self._needs_bearer(join(field, "role"), "role", ctx)
        if trigger.event in ("hit_dealt", "hit_taken"):
            self._needs_bearer(join(field, "event"), trigger.event, ctx)
        for role in ("cause", "subject"):
            actor = getattr(trigger, role)
            if actor is not None and actor.relation is not None:
                self._needs_bearer(join(join(field, role), "relation"), "relation", ctx)

    def _effect(self, field: str, effect: object, ctx: Context) -> None:
        """Checks an effect against the context it is in.

        Args:
            field: Path of the effect.
            effect: The effect.
            ctx: Context it is in.
        """
        kind = getattr(effect, "type", "")
        if kind in DIRECTION_ONLY and not ctx.direction:
            self.error(field, f"{kind} is only in the scenario direction")
        if isinstance(effect, DamageEffect):
            if effect.power is not None and not ctx.source:
                reason = f"power needs a source, and {ctx.label} has none"
                self.error(join(field, "power"), reason)
        elif isinstance(effect, ApplyStatusEffect):
            status = self.catalog.statuses.get(effect.status)
            if effect.charges is not None and status and status.charges is None:
                self.error(
                    join(field, "charges"), f'status "{effect.status}" has no charges'
                )
            elif (
                effect.charges is not None
                and status
                and status.charges is not None
                and effect.charges > status.charges
            ):
                held = status.charges
                self.error(
                    join(field, "charges"),
                    f'status "{effect.status}" holds at most '
                    f"{held} charge{'' if held == 1 else 's'}",
                )
        elif isinstance(effect, RemoveChargesEffect):
            status = self.catalog.statuses.get(effect.status)
            if status and status.charges is None:
                self.error(
                    join(field, "status"), f'status "{effect.status}" has no charges'
                )
        elif isinstance(effect, ReduceHitEffect | CancelHitEffect):
            if ctx.event != "hit_incoming":
                self.error(field, f"{kind} is only for reactions to hit_incoming")
        elif isinstance(effect, UseSkillEffect | GiveSkillEffect):
            if isinstance(effect, UseSkillEffect) and not ctx.bearer:
                self._needs_bearer(field, "use_skill", ctx)
            skill = self.catalog.skills.get(effect.skill)
            if skill is not None and _needs_grid(skill) and self._has_no_grid():
                self.error(
                    join(field, "skill"), self._no_grid(f'skill "{effect.skill}"')
                )
        elif isinstance(effect, CreateZoneEffect):
            # In a skill the units that have it are checked, not the skill.
            if ctx.events and self._has_no_grid():
                self.error(field, self._no_grid("create_zone"))
        elif isinstance(effect, EnterEffect):
            self._enter(field, effect)

    def _enter(self, field: str, effect: EnterEffect) -> None:
        """Checks the unit that enters and the cell where it does.

        The unit has to be in the reserve of the scenario; the cell is checked
        against the grid.

        Args:
            field: Path of the effect.
            effect: The effect.
        """
        scenario = self.scenario
        if scenario is None:
            return
        if all(unit.id != effect.unit for unit in scenario.reserve):
            self.error(
                join(field, "unit"),
                f'unit "{effect.unit}" is not in the reserve of scenario '
                f'"{scenario.id}"',
            )
        where = join(field, "cell")
        if scenario.board is None:
            if effect.cell is not None:
                self.error(where, self._no_grid("a cell"))
        elif effect.cell is None:
            self.error(where, "a cell is needed on a grid")
        else:
            x, y = effect.cell
            board = scenario.board
            if not (0 <= x < board.width and 0 <= y < board.height):
                self.error(where, f"cell ({x}, {y}) is outside the board")

    def scenario_rules(self) -> None:
        """Checks the scenario itself: its units, its place and its reserve."""
        scenario = self.scenario
        assert scenario is not None
        self.nodes(list(walk_scenario(scenario)))
        taken: dict[tuple[int, int], str] = {}
        seen: set[str] = set()
        for group, units in (("units", scenario.units), ("reserve", scenario.reserve)):
            for i, unit in enumerate(units):
                where = f"{group}[{i}]"
                if unit.id in seen:
                    self.error(join(where, "id"), f'duplicate unit "{unit.id}"')
                seen.add(unit.id)
                resolved, problems = merge_unit(self.catalog, unit)
                for problem in problems:
                    self.error(join(where, problem.field), str(problem))
                self._position(where, group == "reserve", unit.id, unit.position, taken)
                if resolved is None:
                    continue
                board = scenario.board
                if board is not None and resolved.stats.movement_range is None:
                    self.error(join(where, "stats.movement_range"), "needed on a grid")
                if board is None:
                    self._grid_skills(where, unit.skills is not None, resolved.skills)
        if scenario.reserve and not scenario.objectives:
            reason = (
                "reserve needs objectives: the default ones would end the "
                "battle before the reinforcements enter"
            )
            self.error("objectives", reason)

    def _position(
        self,
        where: str,
        reserve: bool,
        unit_id: str,
        position: tuple[int, int] | None,
        taken: dict[tuple[int, int], str],
    ) -> None:
        """Checks the place a unit starts on.

        Args:
            where: Path of the unit.
            reserve: Whether the unit is in the reserve.
            unit_id: Id of the unit.
            position: Cell it starts on, if it has one.
            taken: Cells of the units checked so far with their ids; the cell
                of this unit is added.
        """
        scenario = self.scenario
        assert scenario is not None
        at = join(where, "position")
        board = scenario.board
        if board is None:
            if position is not None:
                self.error(
                    at, f'scenario "{scenario.id}" has no grid: units have no position'
                )
        elif reserve:
            if position is not None:
                self.error(
                    at, "a reserve unit has no position: it gets a cell when it enters"
                )
        elif position is None:
            self.error(at, "needs a position on a grid")
        else:
            x, y = position
            if not (0 <= x < board.width and 0 <= y < board.height):
                self.error(at, f"cell ({x}, {y}) is outside the board")
            elif (x, y) in {(ox, oy) for ox, oy in board.obstacles}:
                self.error(at, f"cell ({x}, {y}) is an obstacle")
            elif (x, y) in taken:
                self.error(at, f'cell ({x}, {y}) is occupied by unit "{taken[x, y]}"')
            else:
                taken[x, y] = unit_id

    def _grid_skills(self, where: str, written: bool, skills: tuple[str, ...]) -> None:
        """Checks that a unit of a battle without a grid has no skill that needs one.

        Args:
            where: Path of the unit.
            written: Whether the scenario writes the skills of the unit; if
                not they come from the unit model.
            skills: Ids of the skills of the unit.
        """
        for i, skill_id in enumerate(skills):
            skill = self.catalog.skills.get(skill_id)
            if skill is not None and _needs_grid(skill):
                at = join(where, f"skills[{i}]") if written else join(where, "unit")
                self.error(at, self._no_grid(f'skill "{skill_id}"'))


def check_catalog(catalog: Catalog) -> list[ContentError]:
    """Checks what the contents of a catalog name and where they use it.

    Args:
        catalog: The catalog.

    Returns:
        Every problem found, none twice: first those of each content looked at
        by itself, in the order of `KINDS`; then, for each scenario, those of
        the scenario and of the contents it uses.
    """
    errors: list[ContentError] = []
    for kind in KINDS:
        if kind == "scenarios":
            continue
        for content_id, definition in getattr(catalog, kind).items():
            run = _Pass(catalog, catalog.paths[kind, content_id], None)
            run.nodes(list(walk_content(definition)))
            errors.extend(run.errors)
    for scenario in catalog.scenarios.values():
        run = _Pass(catalog, catalog.paths["scenarios", scenario.id], scenario)
        run.scenario_rules()
        errors.extend(run.errors)
        for kind, content_id, source in used_in(catalog, scenario):
            definition = getattr(catalog, kind)[content_id]
            run = _Pass(catalog, catalog.paths[kind, content_id], scenario)
            run.nodes(list(walk_content(definition, source=source)))
            errors.extend(run.errors)
    return list(dict.fromkeys(errors))
