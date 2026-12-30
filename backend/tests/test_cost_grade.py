"""The colour of an ePlay24 price, from its average gain or loss."""

import pytest

from app.config import Settings, settings
from app.engine.decision.value import CostGrade, cost_grade, expected_value


@pytest.mark.parametrize(
    ("probability", "odds", "grade"),
    [
        (0.5, 2.01, CostGrade.GREEN),
        (0.5, 2.0, CostGrade.YELLOW),  # exactly fair: it gains nothing
        (0.5, 1.94, CostGrade.YELLOW),  # loses exactly 3%
        (0.5, 1.93, CostGrade.RED),
        (0.807, 1.21, CostGrade.YELLOW),
        (0.807, 1.24, CostGrade.GREEN),
    ],
)
def test_green_gains_yellow_loses_up_to_three_per_cent_red_more(probability, odds, grade):
    assert cost_grade(expected_value(probability, odds)) == grade


def test_the_limit_comes_from_the_settings(monkeypatch):
    monkeypatch.setenv("YELLOW_MAX_LOSS", "0.05")
    assert Settings().yellow_max_loss == 0.05
    assert cost_grade(-0.04) == CostGrade.RED
    monkeypatch.setattr(settings, "yellow_max_loss", 0.05)
    assert cost_grade(-0.04) == CostGrade.YELLOW
