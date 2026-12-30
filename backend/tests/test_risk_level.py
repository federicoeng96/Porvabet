"""Risk level = band of the odds; the best selection inside each band."""

from datetime import date

import numpy as np
import pytest

from app.config import settings
from app.engine.decision.markets import (
    GOAL_MARKETS,
    MATCH_RESULT,
    OVER_UNDER_2_5,
    MatchMarket,
    outcome_probabilities,
)
from app.engine.decision.risk_level import ESTIMATED, estimated_odds, risk_band, risk_level
from app.engine.decision.selection import (
    Candidate,
    Reason,
    Usual,
    build_candidates,
    build_risk_ladders,
    pairings,
    reason_for,
)
from app.engine.statistical.coherent_scores import AWAY_GOALS, HOME_GOALS, coherent_score_matrices
from app.engine.statistical.market_ratings import remove_margin
from app.models.enums import MarketCategory, MarketFamily

AVERAGE = "Market Average"
DOUBLE_CHANCE = MatchMarket(MarketCategory.DOUBLE_CHANCE)
GOAL = MatchMarket(MarketCategory.BOTH_TEAMS_TO_SCORE)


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


CORNERS = MatchMarket(MarketCategory.CORNERS, 9.5)
CARDS = MatchMarket(MarketCategory.CARDS, 3.5)


def _in_level_5(market, code, probability, odds=1.80, source=AVERAGE, **kwargs):
    return Candidate(market, code, probability, odds, source, **kwargs)


def _estimated(market, code, probability, usual, spread=0.1, odds=1.80):
    return _in_level_5(market, code, probability, odds, ESTIMATED, verified=False, usual=Usual(usual, spread))


def _level(candidates, level=5, family=None):
    return build_risk_ladders(candidates)[family][level - 1]


def test_a_real_value_comes_first():
    value = _in_level_5(OVER_UNDER_2_5, "OVER", 0.58)  # +4%
    better = _in_level_5(MATCH_RESULT, "HOME", 0.60)
    unusual = _estimated(CORNERS, "OVER", 0.52, usual=0.20)
    assert _level([unusual, value, better]).picks == (better, value, unusual)


def test_a_value_smaller_than_the_usual_error_does_not_count():
    noise = _in_level_5(GOAL, "YES", 0.56, usual=Usual(0.55, 0.1))  # +0.8%, the error is 1.4 points
    unusual = _estimated(CORNERS, "OVER", 0.52, usual=0.40)
    assert _level([noise, unusual]).main == unusual


def test_without_a_value_the_most_unusual_for_this_match_wins():
    """The prices are estimated from the probabilities: they cannot decide."""
    ordinary = _estimated(OVER_UNDER_2_5, "OVER", 0.54, usual=0.53)
    unusual = _estimated(CARDS, "OVER", 0.51, usual=0.35)
    less_likely_than_usual = _estimated(CORNERS, "UNDER", 0.53, usual=0.60)
    assert _level([less_likely_than_usual, ordinary, unusual]).picks == (unusual, ordinary, less_likely_than_usual)


def test_families_with_more_bets_are_not_favoured():
    """The best of the four goals bets stands out more than the only bet on the result
    in an ordinary match: the same distance from the average is worth less."""
    goals = _estimated(OVER_UNDER_2_5, "OVER", 0.53, usual=0.42)
    result = _estimated(MATCH_RESULT, "HOME", 0.53, usual=0.43)
    assert _level([goals, result]).main == result


def test_main_and_alternatives_come_from_different_families():
    over_corners = _estimated(CORNERS, "OVER", 0.53, usual=0.30)
    team_corners = _estimated(MatchMarket(MarketCategory.CORNERS, 4.5, "HOME"), "OVER", 0.53, usual=0.31)
    goals = _estimated(OVER_UNDER_2_5, "OVER", 0.53, usual=0.33)
    cards = _estimated(CARDS, "OVER", 0.53, usual=0.52)
    candidates = [over_corners, team_corners, goals, cards]
    assert _level(candidates).picks == (over_corners, goals, cards)
    # Only two families in the band: the third selection is another bet of the first.
    assert _level([over_corners, team_corners, cards]).picks == (over_corners, cards, team_corners)


def test_inside_a_family_only_its_markets_and_never_the_same_bet_twice():
    over_goals = _estimated(OVER_UNDER_2_5, "OVER", 0.53, usual=0.40)
    same_bet = _estimated(MatchMarket(MarketCategory.TOTAL_GOALS, 3.5), "UNDER", 0.53, usual=0.45)
    both_score = _estimated(GOAL, "YES", 0.52, usual=0.48)
    corners = _estimated(CORNERS, "OVER", 0.53, usual=0.20)
    candidates = [over_goals, same_bet, both_score, corners]
    assert _level(candidates, family=MarketFamily.GOALS).picks == (over_goals, both_score)
    assert _level(candidates, family=MarketFamily.CORNERS).picks == (corners,)
    assert _level(candidates, family=MarketFamily.CARDS).main is None
    # The favourite and the double chance against it are two different bets.
    home, against = _in_level_5(MATCH_RESULT, "HOME", 0.52), _in_level_5(DOUBLE_CHANCE, "DRAW_AWAY", 0.51)
    assert set(_level([home, against], family=MarketFamily.RESULT).picks) == {home, against}


@pytest.mark.parametrize(
    ("probability", "usual", "odds", "value", "reason"),
    [
        (0.58, 0.60, 1.80, 0.044, Reason.VALUE),
        (0.56, 0.50, 1.80, 0.008, Reason.UNUSUAL),  # less than the usual error of the market
        (0.56, 0.60, 1.80, 0.008, Reason.ORDINARY),
        (0.80, 0.60, 1.80, 0.440, Reason.UNUSUAL),  # a price to check is not a value
        (0.56, 0.50, 1.70, None, Reason.UNUSUAL),  # estimated price
        (0.56, None, 1.70, None, Reason.ORDINARY),
    ],
)
def test_why_a_selection_was_chosen(probability, usual, odds, value, reason):
    assert reason_for(GOAL.category, probability, usual, odds, value) == reason


def test_a_value_is_never_given_as_the_reason_without_a_market_reference():
    assert reason_for(MarketCategory.CORNERS, 0.6, 0.5, 5.0, None) == Reason.UNUSUAL


def test_a_price_below_the_typical_one_is_passed_over():
    low = _in_level_5(CORNERS, "OVER", 0.52, 1.72, "Sisal", verified=False, usual=Usual(0.3, 0.1), typical_odds=1.80)
    other = _estimated(CARDS, "OVER", 0.52, usual=0.50)
    assert _level([low, other]).picks == (other, low)


def test_what_is_usual_is_measured_on_the_teams_of_this_season():
    played = [(date(2024, 1, 1), "Relegated", "A"), (date(2025, 12, 1), "A", "B"), (date(2025, 12, 8), "C", "A")]
    homes, aways = pairings(played)
    assert sorted(zip(homes, aways, strict=True)) == [("A", "B"), ("A", "C"), ("B", "A"), ("B", "C"), ("C", "A"), ("C", "B")]


def test_an_empty_band_stays_empty():
    ladder = build_risk_ladders([_in_level_5(MATCH_RESULT, "HOME", 0.56), _in_level_5(GOAL, "NO", 0.5, odds=1.05)])[None]
    assert [lvl.risk_level for lvl in ladder] == list(range(1, 11))
    assert [lvl.risk_level for lvl in ladder if lvl.main] == [5]
    assert ladder[4].alternatives == ()
    # A chance in fifty is too close to the model's error to be proposed.
    assert _level([_estimated(CORNERS, "UNDER", 0.02, usual=0.01, odds=40)], level=10).main is None


def test_a_price_to_check_is_not_preferred():
    typo = _in_level_5(MATCH_RESULT, "HOME", 0.80, source="Sisal")  # value +44%
    normal = _in_level_5(OVER_UNDER_2_5, "OVER", 0.52)
    assert _level([typo, normal]).main == normal


def test_odds_used_typed_then_average_then_estimated():
    matrix = coherent_score_matrices(np.array([[0.45, 0.27, 0.28, 0.52]]))[0]
    probabilities = outcome_probabilities(matrix)
    home, draw = (MATCH_RESULT, "HOME"), (MATCH_RESULT, "DRAW")
    candidates = {
        (c.market, c.code): c
        for c in build_candidates(
            probabilities,
            {home: 2.1, draw: 3.5},
            {home: (2.05, "Sisal")},
            dict.fromkeys(probabilities, True),
            dict.fromkeys(probabilities, Usual(0.4, 0.1)),
        )
    }
    assert (candidates[home].odds, candidates[home].odds_source) == (2.05, "Sisal")
    assert (candidates[draw].odds, candidates[draw].odds_source) == (3.5, AVERAGE)
    assert candidates[draw].value == pytest.approx(0.27 * 3.5 - 1)
    away = candidates[MATCH_RESULT, "AWAY"]
    assert away.odds_source == ESTIMATED
    assert away.odds < 1 / 0.28
    assert away.value is None  # a price made from the probability says nothing about it
