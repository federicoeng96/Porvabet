"""The probability shown to the user: a blend of the goals model and the market.

The market's fair price comes from the average pre-match odds of all bookmakers
with the margin removed. Without that average there is nothing to check the model
against: the model's probability is shown as "non verificato", with no value and
no alert.
"""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from app.engine.decision.markets import (
    MATCH_RESULT,
    OVER_UNDER_2_5,
    Outcome,
    outcome_probabilities,
    outcome_probabilities_by_match,
)
from app.engine.statistical.coherent_scores import coherent_score_matrices
from app.engine.statistical.dixon_coles import DixonColesModel
from app.engine.statistical.market_ratings import remove_margin, score_matrices

# Share of the model, chosen on 2017/18-2024/25 only by
# `scripts/blend_and_simulate.py` (BACKTEST_SPEC.md). The gain over the market alone
# is within chance: read it as "the model adds next to nothing", not as an edge.
MODEL_WEIGHT = 0.15

REFERENCE_BOOKMAKER = "Market Average"


def market_fair_probabilities(odds: dict[str, float], outcomes: tuple[str, ...]) -> dict[str, float] | None:
    """Margin-free probabilities from one bookmaker's odds. None if any is missing:
    the margin can only be removed from a complete market."""
    if any(o not in odds for o in outcomes):
        return None
    fair = remove_margin([odds[o] for o in outcomes])
    return {o: float(p) for o, p in zip(outcomes, fair, strict=True)}


def final_probability(model: float, market: float | None) -> float:
    return model if market is None else MODEL_WEIGHT * model + (1 - MODEL_WEIGHT) * market


@dataclass(frozen=True)
class GoalProbability:
    final: float
    model: float
    market: float | None  # None: the average odds it needs are missing


def goal_probabilities(
    model_scores: np.ndarray, average_odds: Mapping[Outcome, float]
) -> dict[Outcome, GoalProbability]:
    """Every goals market from the model's exact scores and the average 1X2 and
    over/under 2.5 odds. Those two are blended with the market; all the others are
    read from the exact scores that agree with them."""
    model = outcome_probabilities(model_scores)
    market: dict[Outcome, float] = {}
    for reference in (MATCH_RESULT, OVER_UNDER_2_5):
        odds = {code: average_odds[reference, code] for code in reference.codes if (reference, code) in average_odds}
        fair = market_fair_probabilities(odds, reference.codes) or {}
        market.update({(reference, code): p for code, p in fair.items()})

    targets = [(MATCH_RESULT, "HOME"), (MATCH_RESULT, "DRAW"), (MATCH_RESULT, "AWAY"), (OVER_UNDER_2_5, "OVER")]
    final_scores, market_scores = coherent_score_matrices(
        np.array(
            [
                [final_probability(model[o], market.get(o)) for o in targets],
                [market.get(o, model[o]) for o in targets],
            ]
        )
    )
    final, market_all = outcome_probabilities(final_scores), outcome_probabilities(market_scores)

    def has_reference(outcome: Outcome) -> bool:
        if outcome[0].family == MATCH_RESULT.family:
            return targets[0] in market
        return targets[3] in market and (outcome[0] == OVER_UNDER_2_5 or targets[0] in market)

    return {o: GoalProbability(final[o], model[o], market_all[o] if has_reference(o) else None) for o in model}


def league_goal_probabilities(
    model: DixonColesModel, home_teams: list[str], away_teams: list[str]
) -> dict[Outcome, np.ndarray]:
    """The model's probability of every goals market in many matches, to know what is
    usual in a league."""
    goals = np.array([model.expected_goals(h, a) for h, a in zip(home_teams, away_teams, strict=True)])
    return outcome_probabilities_by_match(score_matrices(*goals.T))
