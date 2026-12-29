"""Synthetic checks of the market-odds goals model, no-leakage included."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest

from app.backtest.runner import generate_match_candidates
from app.engine.statistical.dixon_coles import DixonColesModel, GoalMatchInput
from app.engine.statistical.market_ratings import (
    MarketRatingsModel,
    _market_probabilities,
    implied_goals,
    implied_goals_from_quotes,
    remove_margin,
)
from app.providers.base.dto import HistoricalMatchRecord

TEAMS = {"A": 0.5, "B": 0.25, "C": 0.0, "D": -0.25, "E": -0.5, "F": 0.1}  # true strength


def _true_goals(home: str, away: str) -> tuple[float, float]:
    difference = TEAMS[home] - TEAMS[away]
    return float(np.exp(0.3 + difference)), float(np.exp(0.1 - difference))


def _odds(home_goals: float, away_goals: float, margin: float = 1.0) -> tuple[list[float], list[float]]:
    home, draw, away, over = _market_probabilities(np.array([home_goals]), np.array([away_goals]))[0]
    return [1 / (p * margin) for p in (home, draw, away)], [1 / (p * margin) for p in (over, 1 - over)]


def _records(n_rounds: int = 40, margin: float = 1.04) -> list[HistoricalMatchRecord]:
    """Weekly rounds with random scores and closing odds that know the true strengths."""
    rng = np.random.default_rng(7)
    start = datetime(2023, 1, 7, 15, tzinfo=UTC)
    records = []
    for week in range(n_rounds):
        order = rng.permutation(list(TEAMS))
        for home, away in zip(order[:3], order[3:], strict=True):
            goals = _true_goals(home, away)
            result, over_under = _odds(*goals, margin=margin)
            records.append(
                HistoricalMatchRecord(
                    competition_code="EPL",
                    season_label="test",
                    kickoff_utc=start + timedelta(weeks=week),
                    home_team_name=str(home),
                    away_team_name=str(away),
                    home_goals_ft=int(rng.poisson(goals[0])),
                    away_goals_ft=int(rng.poisson(goals[1])),
                    home_goals_ht=0,
                    away_goals_ht=0,
                    closing_odds_1x2={"Market Average (closing)": dict(zip("HDA", result, strict=True))},
                    closing_odds_over_under_2_5={
                        "Market Average (closing)": dict(zip(("OVER", "UNDER"), over_under, strict=True))
                    },
                )
            )
    return records


def _probabilities(records, factory=MarketRatingsModel, **kwargs) -> dict:
    return {
        (mc.match.kickoff_utc, mc.match.home_team_name): [c.probability for c in mc.candidates]
        for mc in generate_match_candidates(records, min_training_matches=30, model_factory=factory, **kwargs)
    }


def test_remove_margin_gives_probabilities_and_takes_more_from_longshots():
    odds = np.array([1.30, 5.5, 11.0])
    fair = remove_margin(odds)
    assert fair.sum() == pytest.approx(1.0)
    kept = fair * odds
    assert kept[0] > kept[1] > kept[2]


def test_implied_goals_recovers_the_goals_behind_the_odds():
    expected = [(1.9, 0.8), (1.1, 1.6), (3.2, 0.5)]
    found = implied_goals([_odds(*expected[0]), None, _odds(*expected[1]), _odds(*expected[2])])
    assert found[1] is None
    for goals, target in zip([found[0], found[2], found[3]], expected, strict=True):
        assert goals == pytest.approx(target, abs=1e-3)


def test_implied_goals_rejects_odds_no_scoreline_can_explain():
    # Sure draw together with a sure over 2.5: a data error, not a match.
    assert implied_goals([([20.0, 1.05, 20.0], [1.05, 15.0])]) == [None]


def test_quotes_ignore_stale_pinnacle_and_never_use_opening_1x2():
    good, stale = _odds(2.0, 0.8), _odds(0.8, 2.0)

    def books(name, odds):
        return {name: dict(zip("HDA", odds[0], strict=True))}, {name: dict(zip(("OVER", "UNDER"), odds[1], strict=True))}

    pinnacle, average = books("Pinnacle (closing)", stale), books("Market Average (closing)", good)
    both = ({**pinnacle[0], **average[0]}, {**pinnacle[1], **average[1]})
    before, after = implied_goals_from_quotes([(date(2025, 7, 22), *both), (date(2025, 7, 23), *both)])
    assert before == pytest.approx((0.8, 2.0), abs=1e-3)
    assert after == pytest.approx((2.0, 0.8), abs=1e-3)
    assert implied_goals_from_quotes([(date(2024, 1, 1), *books("Market Average", good))]) == [None]


def test_odds_teach_true_strengths_better_than_few_scores():
    records = _records(margin=1.0)
    truth = np.array([TEAMS[t] for t in sorted(TEAMS)])
    inputs = [
        GoalMatchInput(r.home_team_name, r.away_team_name, r.home_goals_ft, r.away_goals_ft, r.kickoff_utc.date(), goals)
        for r, goals in zip(
            records,
            implied_goals_from_quotes(
                [(r.kickoff_utc.date(), r.closing_odds_1x2, r.closing_odds_over_under_2_5) for r in records]
            ),
            strict=True,
        )
    ]

    def error(model):
        params = model.fit(inputs)
        # Only differences between teams matter: a common shift moves into the goal level.
        miss = np.array([params.attack[t] for t in sorted(TEAMS)]) - truth
        return np.abs(miss - miss.mean()).max()

    assert error(MarketRatingsModel()) < 0.01
    assert error(MarketRatingsModel(market_weight=0)) > 0.1


def test_match_odds_and_score_never_reach_its_own_prediction():
    records = _records()
    target = records[-1].kickoff_utc
    baseline = _probabilities(records)

    fake_result, fake_over_under = _odds(0.3, 3.5, margin=1.04)
    tampered = [
        replace(
            r,
            home_goals_ft=0,
            away_goals_ft=9,
            closing_odds_1x2={"Market Average (closing)": dict(zip("HDA", fake_result, strict=True))},
            closing_odds_over_under_2_5={
                "Market Average (closing)": dict(zip(("OVER", "UNDER"), fake_over_under, strict=True))
            },
        )
        if r.kickoff_utc == target
        else r
        for r in records
    ]
    assert _probabilities(tampered) == baseline  # neither its own nor any earlier prediction moves

    # The same tampering one round earlier is legitimate past information.
    previous = target - timedelta(weeks=1)
    moved = [replace(t, kickoff_utc=previous) if t.kickoff_utc == target else r for r, t in zip(records, tampered, strict=True)]
    moved += [r for r in records if r.kickoff_utc == target]
    changed = _probabilities(moved)
    assert any(changed[k] != baseline[k] for k in baseline if k[0] == target)


@pytest.mark.parametrize("factory", [DixonColesModel, MarketRatingsModel])
def test_predict_from_only_skips_earlier_predictions(factory):
    records = _records(20)
    start = records[-6].kickoff_utc.date()
    full = _probabilities(records, factory)
    assert _probabilities(records, factory, predict_from=start) == {k: v for k, v in full.items() if k[0].date() >= start}
