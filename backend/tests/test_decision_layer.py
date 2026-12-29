import pytest

from app.engine.decision.fair_odds import fair_odds
from app.engine.decision.value import (
    ALERT_THRESHOLD_INTERESTING,
    ALERT_THRESHOLD_STRONG,
    classify_alert,
    discrepancy_pct,
    expected_value,
)
from app.models.enums import AlertLevel


def test_fair_odds_is_inverse_of_probability():
    assert fair_odds(0.5) == pytest.approx(2.0)
    assert fair_odds(0.25) == pytest.approx(4.0)


def test_fair_odds_rejects_invalid_probability():
    with pytest.raises(ValueError):
        fair_odds(0.0)
    with pytest.raises(ValueError):
        fair_odds(1.5)


def test_expected_value_breakeven_at_fair_odds():
    assert expected_value(0.5, 2.0) == pytest.approx(0.0)
    assert expected_value(0.5, 2.5) > 0
    assert expected_value(0.5, 1.5) < 0


def test_discrepancy_and_alert_thresholds():
    # Model says 60%, market implies 1/1.9 ≈ 52.6% -> ~14% relative discrepancy -> INTERESTING
    disc = discrepancy_pct(0.60, 1.9)
    assert ALERT_THRESHOLD_INTERESTING <= abs(disc) < ALERT_THRESHOLD_STRONG
    assert classify_alert(disc) == AlertLevel.INTERESTING

    disc_strong = discrepancy_pct(0.60, 1.3)  # market implies ~77%, model says 60% -> big gap
    assert classify_alert(disc_strong) == AlertLevel.STRONG

    disc_none = discrepancy_pct(0.50, 2.0)  # matches fair odds exactly
    assert classify_alert(disc_none) == AlertLevel.NONE
