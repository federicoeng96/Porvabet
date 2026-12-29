"""Tests for `run_walk_forward_backtest`.

Every team/match here is SYNTHETIC (fictional teams), used only to exercise
the walk-forward wiring — never real data.
"""

import random
from datetime import UTC, date, datetime, timedelta

from app.backtest.runner import MIN_TRAINING_MATCHES, _pick_odds, run_walk_forward_backtest
from app.providers.base.dto import HistoricalMatchRecord

SYNTHETIC_TEAMS = ["Synth A", "Synth B", "Synth C", "Synth D", "Synth E", "Synth F"]


def _synthetic_matches(n_rounds: int) -> list[HistoricalMatchRecord]:
    rng = random.Random(42)
    strength = {t: rng.uniform(0.7, 1.8) for t in SYNTHETIC_TEAMS}
    start = datetime(2020, 8, 1, 15, 0, tzinfo=UTC)
    matches = []
    for round_i in range(n_rounds):
        teams = SYNTHETIC_TEAMS[:]
        rng.shuffle(teams)
        for i in range(0, len(teams), 2):
            home, away = teams[i], teams[i + 1]
            lam, mu = strength[home] * 1.3, strength[away]
            home_goals = min(int(rng.gammavariate(max(lam, 0.1), 1)), 6)
            away_goals = min(int(rng.gammavariate(max(mu, 0.1), 1)), 6)
            kickoff = start + timedelta(days=7 * round_i)
            matches.append(
                HistoricalMatchRecord(
                    competition_code="EPL",
                    season_label="2020/2021",
                    kickoff_utc=kickoff,
                    home_team_name=home,
                    away_team_name=away,
                    home_goals_ft=home_goals,
                    away_goals_ft=away_goals,
                    home_goals_ht=None,
                    away_goals_ht=None,
                    closing_odds_1x2={"Market Average": {"H": 2.0, "D": 3.3, "A": 3.8}},
                    closing_odds_over_under_2_5={"Market Average": {"OVER": 1.9, "UNDER": 1.9}},
                    external_ref=f"synth-backtest:{round_i}:{home}:{away}",
                )
            )
    return matches


def test_run_walk_forward_backtest_resolves_every_priced_outcome_once():
    # 3 matches/round x enough rounds to clear MIN_TRAINING_MATCHES with
    # plenty of evaluation matches left over.
    resolved = run_walk_forward_backtest(_synthetic_matches((MIN_TRAINING_MATCHES // 3) + 20))

    by_match: dict = {}
    for r in resolved:
        by_match.setdefault((r.match_date, r.home_team), []).append(r)
    assert by_match
    for outcomes in by_match.values():
        assert sorted(r.outcome_code for r in outcomes) == ["AWAY", "DRAW", "HOME", "OVER", "UNDER"]
        assert sum(r.won for r in outcomes) == 2  # one 1X2 outcome, one over/under


def test_run_walk_forward_backtest_returns_nothing_below_min_training():
    # Well under MIN_TRAINING_MATCHES — no batch should ever be evaluated.
    matches = _synthetic_matches(n_rounds=3)
    resolved = run_walk_forward_backtest(matches)
    assert resolved == []


def test_pick_odds_ignores_pinnacle_once_its_feed_went_stale():
    odds = {
        "Pinnacle (closing)": {"H": 2.5},
        "Pinnacle": {"H": 2.4},
        "Market Average (closing)": {"H": 2.0},
    }
    assert _pick_odds(odds, date(2025, 7, 22)) == {"H": 2.5}
    assert _pick_odds(odds, date(2025, 7, 23)) == {"H": 2.0}
    assert _pick_odds({"Pinnacle": {"H": 2.4}}, date(2025, 8, 1)) is None
