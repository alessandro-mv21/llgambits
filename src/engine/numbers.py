"""Limits of the integers the rules are computed with.

The engine computes with Python integers, which have no upper bound. A game
engine working with signed 64-bit integers wraps around silently instead, so
any value beyond that range marks a computation where the two would disagree.
"""

I64_MAX = 2**63 - 1
"""Largest value of a signed 64-bit integer."""


def exceeds_i64(*values: int) -> bool:
    """Tells whether any value is too large for a signed 64-bit integer.

    Args:
        *values: Integers to check, typically the intermediate results of one
            computation.

    Returns:
        True if the absolute value of at least one of them is greater than
        `I64_MAX`. False otherwise, including when no value is given.
    """
    return any(abs(value) > I64_MAX for value in values)
