"""Risk level = band of the odds; the best selection inside each band."""

import numpy as np
import pytest

from app.config import settings
from app.engine.decision.goal_markets import (
    GOAL_MARKETS,
    MATCH_RESULT,
    OVER_UNDER_2_5,
    GoalMarket,
    outcome_probabilities,
)
from app.engine.decision.risk_level import EPLAY24, ESTIMATED, estimated_odds, risk_band, risk_level
from app.engine.decision.selection import Candidate, build_candidates, build_risk_ladder
from app.engine.statistical.coherent_scores import AWAY_GOALS, HOME_GOALS, coherent_score_matrices
from app.engine.statistical.market_ratings import remove_margin
from app.models.enums import MarketCategory

AVERAGE = "Market Average"
DOUBLE_CHANCE = GoalMarket(MarketCategory.DOUBLE_CHANCE)
GOAL = GoalMarket(MarketCategory.BOTH_TEAMS_TO_SCORE)


@pytest.mark.parametrize(
    ("odds", "level"),
    [
        (1.09, None), (1.10, 1), (1.14, 1), (1.15, 2), (1.30, 3), (1.50, 4), (1.70, 5), (1.99, 5),
        (2.00, 6), (2.40, 7), (3.00, 8), (4.00, 9), (5.99, 9), (6.00, 10), (150.0, 10),
    ],
)  # fmt: skip
def test_odds_on_a_boundary_belong_to_the_higher_level(odds, level):
    assert risk_level(odds) == level


def test_bands_follow_each_other():
    assert risk_band(1) == (1.10, 1.15)
    assert risk_band(10) == (6.00, None)
    assert all(risk_band(n)[1] == risk_band(n + 1)[0] for n in range(1, 10))


def test_estimated_odds_have_the_typical_margin_and_come_back_to_the_fair_ones():
    fair = np.array([[0.5, 0.5], [0.9, 0.1], [0.03, 0.97]])
    odds = estimated_odds(fair)
    assert (1 / odds).sum(axis=1) == pytest.approx(1 + settings.typical_margin, abs=0.01)
    assert (odds < 1 / fair).all()
    assert remove_margin(odds[1]) == pytest.approx(fair[1], abs=0.005)


def test_scores_reproduce_the_given_probabilities_exactly():
    targets = np.array([[0.45, 0.27, 0.28, 0.52], [0.85, 0.10, 0.05, 0.70], [0.2, 0.32, 0.48, 0.35]])
    for target, matrix in zip(targets, coherent_score_matrices(targets), strict=True):
        assert matrix.sum() == pytest.approx(1)
        assert matrix[HOME_GOALS > AWAY_GOALS].sum() == pytest.approx(target[0], abs=1e-9)
        assert matrix[HOME_GOALS == AWAY_GOALS].sum() == pytest.approx(target[1], abs=1e-9)
        assert matrix[HOME_GOALS + AWAY_GOALS > 2].sum() == pytest.approx(target[3], abs=1e-9)


def test_who_wins_each_market():
    def winners(home, away):
        return {
            f"{m.category.value}{m.line or ''}{m.team or ''}:{c}"
            for m in GOAL_MARKETS
            for c in m.codes
            if m.wins(c, home, away)
        }

    won = winners(2, 0)
    assert {"MATCH_RESULT:HOME", "DOUBLE_CHANCE:HOME_DRAW", "DOUBLE_CHANCE:HOME_AWAY"} <= won
    assert {"TOTAL_GOALS1.5:OVER", "TOTAL_GOALS2.5:UNDER", "BOTH_TEAMS_TO_SCORE:NO"} <= won
    assert {"TEAM_GOALS1.5HOME:OVER", "TEAM_GOALS0.5AWAY:UNDER"} <= won
    assert {"MATCH_RESULT:DRAW", "DOUBLE_CHANCE:DRAW_AWAY", "BOTH_TEAMS_TO_SCORE:YES"} <= winners(1, 1)


def _in_level_5(market, code, probability, odds=1.80, source=AVERAGE, **kwargs):
    return Candidate(market, code, probability, odds, source, **kwargs)


def _level(candidates, level=5):
    return build_risk_ladder(candidates)[level - 1]


def test_best_value_wins_and_reliability_decides_between_equals():
    better = _in_level_5(MATCH_RESULT, "HOME", 0.56)
    assert _level([_in_level_5(OVER_UNDER_2_5, "OVER", 0.54), better]).main == better
    # Same price and probability: over/under has been the more precise market.
    reliable = _in_level_5(OVER_UNDER_2_5, "OVER", 0.55)
    assert _level([_in_level_5(GOAL, "YES", 0.55), reliable]).main == reliable


def test_alternatives_are_never_the_same_bet_as_another_one():
    level = _level(
        [
            _in_level_5(MATCH_RESULT, "HOME", 0.56),
            _in_level_5(DOUBLE_CHANCE, "DRAW_AWAY", 0.55),
            _in_level_5(OVER_UNDER_2_5, "OVER", 0.54),
            _in_level_5(GoalMarket(MarketCategory.TOTAL_GOALS, 3.5), "UNDER", 0.53),
            _in_level_5(GOAL, "YES", 0.52),
            _in_level_5(GoalMarket(MarketCategory.TEAM_GOALS, 1.5, "HOME"), "OVER", 0.40),
        ]
    )
    assert [(c.market, c.code) for c in (level.main, *level.alternatives)] == [
        (MATCH_RESULT, "HOME"),
        (OVER_UNDER_2_5, "OVER"),
        (GOAL, "YES"),
    ]


def test_an_empty_band_stays_empty():
    ladder = build_risk_ladder([_in_level_5(MATCH_RESULT, "HOME", 0.56), _in_level_5(GOAL, "NO", 0.5, odds=1.05)])
    assert [lvl.risk_level for lvl in ladder] == list(range(1, 11))
    assert [lvl.risk_level for lvl in ladder if lvl.main] == [5]
    assert ladder[4].alternatives == ()


def test_a_price_to_check_is_not_preferred():
    typo = _in_level_5(MATCH_RESULT, "HOME", 0.80, source=EPLAY24)  # value +44%
    normal = _in_level_5(OVER_UNDER_2_5, "OVER", 0.52)
    assert _level([typo, normal]).main == normal


def test_odds_used_eplay24_then_average_then_estimated():
    matrix = coherent_score_matrices(np.array([[0.45, 0.27, 0.28, 0.52]]))[0]
    probabilities = outcome_probabilities(matrix)
    home, draw = (MATCH_RESULT, "HOME"), (MATCH_RESULT, "DRAW")
    candidates = {
        (c.market, c.code): c
        for c in build_candidates(
            probabilities, {home: 2.1, draw: 3.5}, {home: 2.05}, dict.fromkeys(probabilities, True)
        )
    }
    assert (candidates[home].odds, candidates[home].odds_source) == (2.05, EPLAY24)
    assert (candidates[draw].odds, candidates[draw].odds_source) == (3.5, AVERAGE)
    assert candidates[draw].value == pytest.approx(0.27 * 3.5 - 1)
    away = candidates[MATCH_RESULT, "AWAY"]
    assert away.odds_source == ESTIMATED
    assert away.odds < 1 / 0.28
    assert away.value is None  # a price made from the probability says nothing about it
