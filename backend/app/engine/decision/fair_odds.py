"""From a probability to a price: the fair odds, and the least worth playing.

`fair_odds = 1 / probability` is the base formula requested by the brief. It is
deliberately the *only* thing `fair_odds` does: it assumes `probability` is
already the model's best calibrated estimate. Refinements — a margin-free
"true probability" adjustment, blending with market-implied probability, or a
calibration-curve correction — belong in the calibration step of the modeling
pipeline (see MODEL_SPEC.md "Calibration"), not here, so that this conversion
stays a pure, auditable formula.
"""

import math

from app.config import settings
from app.models.enums import MarketFamily


def fair_odds(probability: float) -> float:
    if not (0.0 < probability <= 1.0):
        raise ValueError(f"probability must be in (0, 1], got {probability}")
    return 1.0 / probability


def minimum_odds(probability: float, family: MarketFamily) -> float:
    """The lowest price worth playing, rounded up to the cent: what is shown is exactly
    what a price is compared with."""
    checked = family in (MarketFamily.RESULT, MarketFamily.GOALS)
    edge = settings.min_edge_result_goals if checked else settings.min_edge_other_markets
    # The inner rounding only removes the noise of binary fractions (2.0600000000000001).
    return math.ceil(round(fair_odds(probability) * (1 + edge) * 100, 6)) / 100
