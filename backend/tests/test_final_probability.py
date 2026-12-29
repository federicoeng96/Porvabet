"""Blend of model and market, and what is shown when there is no market."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from scipy.stats import poisson
from sqlalchemy import select

from app.engine.decision.analysis_runner import MIN_TRAINING_MATCHES, run_analysis_for_match
from app.engine.decision.final_probability import (
    MODEL_WEIGHT,
    final_probability,
    goal_probabilities,
    market_fair_probabilities,
)
from app.engine.decision.goal_markets import MATCH_RESULT, OVER_UNDER_2_5, WINNING_SCORES
from app.engine.decision.value import classify_alert, discrepancy_pct
from app.ingestion.match_ingestion import ingest_upcoming_fixture
from app.models.enums import AlertLevel, MarketCategory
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


def test_goal_probabilities_agree_with_the_blend_and_need_their_own_reference():
    model_scores = np.outer(poisson.pmf(range(11), 1.6), poisson.pmf(range(11), 1.1))
    model_scores /= model_scores.sum()
    result = {(MATCH_RESULT, c): o for c, o in zip(MATCH_RESULT.codes, (2.0, 3.4, 4.0), strict=True)}
    over_under = {(OVER_UNDER_2_5, "OVER"): 1.8, (OVER_UNDER_2_5, "UNDER"): 2.0}

    full = goal_probabilities(model_scores, {**result, **over_under})
    assert all(p.market is not None for p in full.values())
    fair = market_fair_probabilities({c: result[MATCH_RESULT, c] for c in MATCH_RESULT.codes}, MATCH_RESULT.codes)
    for code in MATCH_RESULT.codes:
        p = full[MATCH_RESULT, code]
        assert p.model == pytest.approx(model_scores[WINNING_SCORES[MATCH_RESULT, code]].sum())
        assert p.market == pytest.approx(fair[code])
        assert p.final == pytest.approx(final_probability(p.model, fair[code]))

    # Over/under odds missing: 1X2 and double chance still have their reference.
    partial = goal_probabilities(model_scores, result)
    assert {m.category.value for (m, _), p in partial.items() if p.market is not None} == {
        "MATCH_RESULT",
        "DOUBLE_CHANCE",
    }
    assert partial[OVER_UNDER_2_5, "OVER"].final == pytest.approx(full[OVER_UNDER_2_5, "OVER"].model)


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
        .where(
            Prediction.analysis_version_id == result.analysis_version_id,
            Market.category == MarketCategory.MATCH_RESULT,
        )
    )
    return match, {(category.value, code): p for category, code, p in rows}


def test_analysis_uses_the_blend_and_the_average_odds(db_session):
    average = {"H": 2.0, "D": 3.4, "A": 4.0}
    _, predictions = _analyse(
        db_session,
        {"Market Average": average, "Market Max": {"H": 9.0, "D": 9.0, "A": 9.0}, "Bet365": {"H": 1.95, "D": 3.5, "A": 4.1}},
        # One bookmaker's price is not the average, even when it is the latest.
        OddsQuoteRecord("Betfair", "1X2", "HOME", 2.06, LATER),
    )
    fair = market_fair_probabilities({"HOME": 2.0, "DRAW": 3.4, "AWAY": 4.0}, ("HOME", "DRAW", "AWAY"))
    for code, odds in (("HOME", 2.0), ("DRAW", 3.4), ("AWAY", 4.0)):
        p = predictions["MATCH_RESULT", code]
        assert p.market_probability == pytest.approx(fair[code])
        assert p.probability == pytest.approx(final_probability(p.model_probability, fair[code]))
        assert (p.bookmaker_name, p.bookmaker_odds) == ("Market Average", odds)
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
    assert home.bookmaker_name == "stimata"
    assert home.probability == pytest.approx(home.model_probability)
    assert home.market_probability is None
    assert home.value is None
    assert db_session.scalars(select(Alert)).all() == []
