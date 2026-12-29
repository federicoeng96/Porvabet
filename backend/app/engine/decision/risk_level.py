"""The risk level of a selection: the band its bookmaker's odds fall in, nothing else.

The odds used are, in order: ePlay24's when the user typed them in, the average of
all bookmakers, otherwise an estimate (shown as "stimata"). The bands and the typical
margin are in `app/config.py`.
"""

from bisect import bisect_right

import numpy as np

from app.config import settings

EPLAY24 = "ePlay24"
ESTIMATED = "stimata"


def risk_level(odds: float) -> int | None:
    """None below the first band. Odds on a boundary belong to the higher level."""
    return bisect_right(settings.risk_band_starts, odds) or None


def risk_band(level: int) -> tuple[float, float | None]:
    """Lowest odds of a level, and the odds where the next one starts."""
    starts = settings.risk_band_starts
    return starts[level - 1], starts[level] if level < len(starts) else None


def estimated_odds(fair: np.ndarray) -> np.ndarray:
    """Odds a bookmaker with the typical margin would offer. The last axis holds the
    fair probabilities of all the outcomes of one market. Opposite of `remove_margin`:
    like bookmakers do, it takes more off longshots."""
    fair = np.asarray(fair, dtype=float)
    low, high = np.full(fair.shape[:-1], 0.05), np.ones(fair.shape[:-1])
    for _ in range(40):
        power = (low + high) / 2
        too_low = (fair ** power[..., None]).sum(axis=-1) > 1 + settings.typical_margin
        low, high = np.where(too_low, power, low), np.where(too_low, high, power)
    return np.round(fair ** -low[..., None], 2)
