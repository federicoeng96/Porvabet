"""Corners, cards, fouls and shots: loading the past matches and predicting the lines."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest
from sqlalchemy import event

from app.engine.decision.count_markets import (
    COUNTED_COLUMNS,
    SHOT_COUNTS,
    UNRELIABLE_MARKETS,
    CountPredictor,
    line_probabilities,
    load_played,
)
from app.engine.decision.markets import COUNT_MARKETS
from app.ingestion.match_ingestion import get_or_create_competition, ingest_historical_match
from app.models.enums import MarketCategory
from app.providers.base.dto import HistoricalMatchRecord

TEAMS = ["Count Load A", "Count Load B", "Count Load C", "Count Load D"]
START = datetime(2024, 8, 1, 15, 0, tzinfo=UTC)


def _seed(db_session, n_matches: int, competition: str = "EPL", start: datetime = START, **stats) -> int:
    """Returns the competition's id."""
    rng = np.random.default_rng(7)
    for i in range(n_matches):
        home, away = TEAMS[i % 4], TEAMS[(i + 1 + i // 4 % 3) % 4]
        counts = {
            "home_corners": 5 + i % 3, "away_corners": 3 + i % 4,
            "home_yellow_cards": i % 3, "away_yellow_cards": 2, "away_red_cards": i % 2, "home_red_cards": 0,
            "home_fouls": 11 + int(rng.integers(4)), "away_fouls": 13,
            "home_shots": 14 + i % 5, "away_shots": 10, "home_shots_on_target": 5, "away_shots_on_target": 3 + i % 2,
        }  # fmt: skip
        ingest_historical_match(
            db_session,
            HistoricalMatchRecord(
                competition, "2024/2025", start + timedelta(days=i), home, away, 1, 1, None, None,
                external_ref=f"count-load:{competition}:{start:%Y%m%d}:{i}", **(counts | stats),
            ),
        )  # fmt: skip
    db_session.commit()
    return get_or_create_competition(db_session, competition).id


def test_only_the_matches_before_the_kickoff_are_loaded_oldest_first(db_session):
    epl = _seed(db_session, 8)
    played = load_played(db_session, epl, before=START + timedelta(days=5))
    assert [m.day for m in played] == [(START + timedelta(days=i)).date() for i in range(5)]
    first, second = played[:2]
    assert first.counts[MarketCategory.CORNERS] == (5, 3)
    assert second.counts[MarketCategory.CARDS] == (1, 3)  # a red card counts one
    assert len(load_played(db_session, epl)) == 8


def test_a_match_without_a_count_is_left_out_of_that_count_only(db_session):
    epl = _seed(db_session, 3, home_corners=None)
    assert all(MarketCategory.CORNERS not in m.counts and MarketCategory.FOULS in m.counts for m in load_played(db_session, epl))


def test_serie_a_shots_counted_in_another_way_are_never_used(db_session):
    """From August 2018 to August 2021 the source counted 10 shots per team, not 13."""
    before, during, after = (datetime(year, 9, 5, 15, tzinfo=UTC) for year in (2017, 2019, 2021))
    for start in (before, during, after):
        serie_a = _seed(db_session, 2, "SERIE_A", start)
        epl = _seed(db_session, 2, "EPL", start)
    for m in load_played(db_session, serie_a):
        for category in SHOT_COUNTS:
            assert (category in m.counts) == (m.day.year != 2019)
        assert MarketCategory.CORNERS in m.counts
    assert all(set(SHOT_COUNTS) <= set(m.counts) for m in load_played(db_session, epl))


def test_a_stronger_opponent_leaves_fewer_shots(db_session):
    """TEAMS[0] always takes many shots, TEAMS[1] few: playing one or the other changes
    what a third team is expected to do only through what they concede."""
    played = load_played(db_session, _seed(db_session, 60))
    generous = [
        replace(m, counts=m.counts | {MarketCategory.SHOTS: (m.counts[MarketCategory.SHOTS][0], 20)})
        if m.home_team == TEAMS[0]
        else m
        for m in played
    ]
    market = next(m for m in COUNT_MARKETS if (m.category, m.line, m.team) == (MarketCategory.SHOTS, 11.5, "AWAY"))
    as_of = date(2024, 10, 1)
    against_generous, against_other = (
        CountPredictor(generous, as_of).predict(home, TEAMS[2])[market, "OVER"].probability for home in TEAMS[:2]
    )
    assert against_generous > against_other + 0.1


def test_loading_takes_the_same_queries_however_many_the_matches(db_session):
    """It once took one query per past match."""
    queries = []
    epl = _seed(db_session, 4)
    event.listen(db_session.get_bind(), "before_cursor_execute", lambda *args: queries.append(args[2]))
    load_played(db_session, epl)
    few = len(queries)
    _seed(db_session, 40, start=START + timedelta(days=30))
    queries.clear()
    assert len(load_played(db_session, epl)) == 44
    assert len(queries) <= few + 1


def test_every_line_of_every_count_is_predicted_and_coherent(db_session):
    played = load_played(db_session, _seed(db_session, 60))
    found = CountPredictor(played, date(2024, 10, 1)).predict(TEAMS[0], TEAMS[1])
    assert {market for market, _ in found} == set(COUNT_MARKETS)
    for market in COUNT_MARKETS:
        over, under = found[market, "OVER"], found[market, "UNDER"]
        assert over.probability + under.probability == pytest.approx(1)
        assert over.usual.mean + under.usual.mean == pytest.approx(1)
        assert over.n_matches == 60
    for bet in {m.bet for m in COUNT_MARKETS}:
        overs = [found[m, "OVER"].probability for m in sorted((m for m in COUNT_MARKETS if m.bet == bet), key=lambda m: m.line)]
        assert overs == sorted(overs, reverse=True)


def test_a_line_adds_up_the_counts_above_it(db_session):
    predictor = CountPredictor(load_played(db_session, _seed(db_session, 60)), date(2024, 10, 1))
    ratings = predictor.ratings[MarketCategory.CORNERS]
    total = ratings.probabilities([TEAMS[0]], [TEAMS[1]])[0, 2]
    market = next(m for m in COUNT_MARKETS if m.category == MarketCategory.CORNERS and m.line == 9.5 and m.team is None)
    over = line_probabilities(MarketCategory.CORNERS, ratings, [TEAMS[0]], [TEAMS[1]])[market, "OVER"][0]
    assert over == pytest.approx(total[10:].sum())


def test_nothing_is_invented_for_unknown_teams_or_short_histories(db_session):
    played = load_played(db_session, _seed(db_session, 60))
    assert CountPredictor(played, date(2024, 10, 1)).predict("Never Seen", TEAMS[0]) == {}
    assert CountPredictor(played[:20], date(2024, 10, 1)).predict(TEAMS[0], TEAMS[1]) == {}


def test_what_the_lists_mention_exists():
    assert UNRELIABLE_MARKETS <= set(COUNT_MARKETS)
    assert set(COUNTED_COLUMNS) == {m.category for m in COUNT_MARKETS}
