"""Blend of model and market, and what is shown when there is no market."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.engine.decision.analysis_runner import MIN_TRAINING_MATCHES, run_analysis_for_match
from app.engine.decision.final_probability import (
    MODEL_WEIGHT,
    final_probability,
    market_fair_probabilities,
)
from app.engine.decision.value import classify_alert, discrepancy_pct
from app.ingestion.match_ingestion import ingest_upcoming_fixture
from app.models.enums import AlertLevel
from app.models.market import Market, MarketOutcome
from app.models.prediction import Alert, Prediction
from app.providers.base.dto import OddsQuoteRecord, UpcomingFixtureRecord
from tests.test_analysis_runner import _seed_matches

LATER = datetime(2030, 1, 1, tzinfo=UTC)


class _Odds:
    def __init__(self, *quotes):
        self.quotes = quotes

    def is_available(self):
        return True

    def get_odds_for_match(self, *_):
        return list(self.quotes)


def test_market_fair_probabilities_need_the_complete_market():
    fair = market_fair_probabilities({"HOME": 2.0, "DRAW": 3.3, "AWAY": 3.8}, ("HOME", "DRAW", "AWAY"))
    assert sum(fair.values()) == pytest.approx(1.0)
    assert all(fair[o] < 1 / odds for o, odds in (("HOME", 2.0), ("DRAW", 3.3), ("AWAY", 3.8)))
    assert market_fair_probabilities({"HOME": 2.0, "DRAW": 3.3}, ("HOME", "DRAW", "AWAY")) is None


def test_final_probability():
    assert final_probability(0.6, 0.5) == pytest.approx(MODEL_WEIGHT * 0.6 + (1 - MODEL_WEIGHT) * 0.5)
    assert final_probability(0.6, None) == 0.6  # nothing to blend with


def _analyse(db, odds_1x2, *live_quotes):
    last = _seed_matches(db, n_rounds=MIN_TRAINING_MATCHES // 2 + 6)[-1]
    kickoff = last.kickoff_utc + timedelta(days=7)
    match = ingest_upcoming_fixture(
        db,
        UpcomingFixtureRecord(
            "EPL", "2025/2026", kickoff, "Synth A", "Synth B", "synth:next",
            odds_1x2=odds_1x2, odds_captured_at=kickoff - timedelta(days=1),
        ),
    )  # fmt: skip
    db.flush()
    result = run_analysis_for_match(db, match.id, odds_provider=_Odds(*live_quotes))
    db.flush()
    rows = db.execute(
        select(Market.category, MarketOutcome.code, Prediction)
        .join(MarketOutcome, MarketOutcome.market_id == Market.id)
        .join(Prediction, Prediction.market_outcome_id == MarketOutcome.id)
        .where(Prediction.analysis_version_id == result.analysis_version_id)
    )
    return match, {(category.value, code): p for category, code, p in rows}


def test_analysis_uses_the_blend_and_bet365_in_place_of_eplay24(db_session):
    average = {"H": 2.0, "D": 3.4, "A": 4.0}
    _, predictions = _analyse(
        db_session,
        {"Market Average": average, "Market Max": {"H": 9.0, "D": 9.0, "A": 9.0}, "Bet365": {"H": 1.95, "D": 3.5, "A": 4.1}},
        # More recent, but Bet365 is the stand-in the simulation was made with.
        OddsQuoteRecord("Betfair", "1X2", "HOME", 2.06, LATER),
    )
    fair = market_fair_probabilities({"HOME": 2.0, "DRAW": 3.4, "AWAY": 4.0}, ("HOME", "DRAW", "AWAY"))
    for code, odds in (("HOME", 1.95), ("DRAW", 3.5), ("AWAY", 4.1)):
        p = predictions["MATCH_RESULT", code]
        assert p.market_probability == pytest.approx(fair[code])
        assert p.probability == pytest.approx(final_probability(p.model_probability, fair[code]))
        assert (p.bookmaker_name, p.bookmaker_odds) == ("Bet365", odds)
        assert p.fair_odds == pytest.approx(1 / p.probability)
        assert p.value == pytest.approx(p.probability * odds - 1)
        # The alert compares model and market, not the price on offer.
        level = classify_alert(discrepancy_pct(p.model_probability, 1 / fair[code]))
        alert = db_session.scalar(select(Alert).where(Alert.prediction_id == p.id))
        assert (alert.level if alert else AlertLevel.NONE) == level
    assert sum(predictions["MATCH_RESULT", c].probability for c in ("HOME", "DRAW", "AWAY")) == pytest.approx(1.0)


def test_without_a_market_reference_there_is_no_value_and_no_alert(db_session):
    """A price alone is not enough: the margin can't be removed from one bookmaker's
    odds on one outcome, so nothing says whether the model is right."""
    _, predictions = _analyse(
        db_session, {}, OddsQuoteRecord("Betfair", "1X2", "HOME", 9.0, LATER)
    )
    home = predictions["MATCH_RESULT", "HOME"]
    assert home.bookmaker_odds == 9.0
    assert home.probability == home.model_probability
    assert home.market_probability is None
    assert home.value is None
    assert db_session.scalars(select(Alert)).all() == []
