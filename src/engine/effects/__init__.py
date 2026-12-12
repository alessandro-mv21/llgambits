"""Effects: the changes to the state of a battle and the way they are applied.

Importing this package registers the handlers of every type of effect, which
`Do` finds in `base.HANDLERS`.
"""

from src.engine.effects import direction, life, resources, statuses

__all__ = ["direction", "life", "resources", "statuses"]
