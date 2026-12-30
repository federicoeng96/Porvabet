"""The colour of a typed price, from its average gain or loss."""

import pytest

from app.config import Settings, settings
from app.engine.decision.value import EdgeGrade, edge_grade, expected_value


@pytest.mark.parametrize(
    ("probability", "odds", "grade"),
    [
        (0.5, 2.01, EdgeGrade.GREEN),
        (0.5, 2.0, EdgeGrade.YELLOW),  # exactly fair: it gains nothing
        (0.5, 1.94, EdgeGrade.YELLOW),  # loses exactly 3%
        (0.5, 1.93, EdgeGrade.GREY),
        (0.807, 1.21, EdgeGrade.YELLOW),
        (0.807, 1.24, EdgeGrade.GREEN),
    ],
)
def test_green_gains_yellow_loses_up_to_three_per_cent_red_more(probability, odds, grade):
    assert edge_grade(expected_value(probability, odds), confirmed=True) == grade


def test_the_limit_comes_from_the_settings(monkeypatch):
    monkeypatch.setenv("YELLOW_MAX_LOSS", "0.05")
    assert Settings().yellow_max_loss == 0.05
    assert edge_grade(-0.04, True) == EdgeGrade.GREY
    monkeypatch.setattr(settings, "yellow_max_loss", 0.05)
    assert edge_grade(-0.04, True) == EdgeGrade.YELLOW


def test_an_advantage_only_the_model_sees_is_never_green():
    assert edge_grade(0.05, confirmed=False) == EdgeGrade.MODEL
    assert edge_grade(0.0, confirmed=False) == EdgeGrade.YELLOW
    assert edge_grade(-0.05, confirmed=False) == EdgeGrade.GREY
