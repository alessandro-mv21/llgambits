"""Engine-wide constants."""

BASE_DELAY = 100_000
"""Timeline ticks between two turns of a unit with speed 1.

A unit waits BASE_DELAY // speed ticks after each of its turns.
"""

BASE_DAMAGE_TAKEN = 100
"""Base value of the damage_taken statistic: a unit takes 100% of incoming damage."""
