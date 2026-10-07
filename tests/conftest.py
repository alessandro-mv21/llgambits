"""Fixtures shared by every test."""

from collections.abc import Iterator

import pytest

from src.sim import battle
from src.sim.testing import FixedDice


@pytest.fixture(autouse=True)
def neutral_dice(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Make every new battle roll 100% and never crit, so damage is exact.

    Tests of the random part build their own Dice and assign it to the state.
    """
    monkeypatch.setattr(battle, "Dice", lambda seed: FixedDice())
    yield
