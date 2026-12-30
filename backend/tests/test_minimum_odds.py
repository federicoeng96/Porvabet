"""The price below which a selection is not worth playing."""

import pytest

from app.config import Settings, settings
from app.engine.decision.fair_odds import minimum_odds
from app.models.enums import MarketFamily

CHECKED = [MarketFamily.RESULT, MarketFamily.GOALS]
NOT_CHECKED = [MarketFamily.CORNERS, MarketFamily.CARDS, MarketFamily.FOULS, MarketFamily.SHOTS]


def test_three_per_cent_above_fair_odds_for_result_and_goals_eight_for_the_others():
    assert {minimum_odds(0.5, family) for family in CHECKED} == {2.06}
    assert {minimum_odds(0.5, family) for family in NOT_CHECKED} == {2.16}
    assert {*CHECKED, *NOT_CHECKED} == set(MarketFamily)


@pytest.mark.parametrize("probability", [0.001, 0.137, 0.3333, 0.504, 0.8, 0.999])
def test_rounding_never_goes_below_the_real_minimum(probability):
    shown = minimum_odds(probability, MarketFamily.GOALS)
    exact = 1.03 / probability
    assert exact - 1e-6 <= shown < exact + 0.01
    assert shown == float(f"{shown:.2f}")  # a typed price equal to the one shown reaches it


def test_the_two_percentages_come_from_the_settings(monkeypatch):
    monkeypatch.setenv("MIN_EDGE_OTHER_MARKETS", "0.2")
    assert Settings().min_edge_other_markets == 0.2
    monkeypatch.setattr(settings, "min_edge_result_goals", 0.1)
    monkeypatch.setattr(settings, "min_edge_other_markets", 0.2)
    assert (minimum_odds(0.5, MarketFamily.RESULT), minimum_odds(0.5, MarketFamily.SHOTS)) == (2.2, 2.4)
