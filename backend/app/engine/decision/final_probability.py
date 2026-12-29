"""The probability shown to the user: a blend of the goals model and the market.

The market's fair price comes from the average pre-match odds of all bookmakers
with the margin removed. Without that average there is nothing to check the model
against: the model's probability is shown as "non verificato", with no value and
no alert.
"""

from app.engine.statistical.market_ratings import remove_margin

# Share of the model, chosen on 2017/18-2024/25 only by
# `scripts/blend_and_simulate.py` (BACKTEST_SPEC.md). The gain over the market alone
# is within chance: read it as "the model adds next to nothing", not as an edge.
MODEL_WEIGHT = 0.15

REFERENCE_BOOKMAKER = "Market Average"
# ePlay24 publishes no odds we may read: until the user types them in, Bet365's
# stand in for them.
EPLAY24_STAND_IN = "Bet365"


def market_fair_probabilities(odds: dict[str, float], outcomes: tuple[str, ...]) -> dict[str, float] | None:
    """Margin-free probabilities from one bookmaker's odds. None if any is missing:
    the margin can only be removed from a complete market."""
    if any(o not in odds for o in outcomes):
        return None
    fair = remove_margin([odds[o] for o in outcomes])
    return {o: float(p) for o, p in zip(outcomes, fair, strict=True)}


def final_probability(model: float, market: float | None) -> float:
    return model if market is None else MODEL_WEIGHT * model + (1 - MODEL_WEIGHT) * market
