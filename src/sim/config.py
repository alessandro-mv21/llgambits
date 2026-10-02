"""Engine-wide constants."""

BASE_DELAY = 100_000
"""Timeline ticks between two turns of a unit with speed 1.

A unit waits BASE_DELAY // speed ticks after each of its turns.
"""

BASE_DAMAGE_MULTIPLIER = 100
"""Base value of the outgoing_damage and incoming_damage statistics: 100%."""

DEFAULT_MAX_AP = 10
"""Maximum action points of a unit whose statistics do not set them."""
