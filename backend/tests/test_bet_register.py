"""ePlay24 prices typed in by hand and the register of simulated bets."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.deps import get_db
from app.engine.decision.analysis_runner import run_analysis_for_match
from app.engine.decision.bet_register import OddsNotAccepted, register, save_odds, summarize
from app.engine.decision.final_probability import market_fair_probabilities
from app.ingestion.match_ingestion import ingest_historical_match, ingest_upcoming_fixture
from app.main import app
from app.models.enums import MarketCategory
from app.models.eplay24 import EPlay24Odds
from app.models.market import Market, MarketOutcome
from app.models.prediction import AnalysisVersion, Prediction
from app.providers.base.dto import HistoricalMatchRecord, UpcomingFixtureRecord
from tests.test_analysis_runner import _seed_matches
from tests.test_matches_api import _NoOpOddsProvider

SEASON = "2026/2027"
KICKOFF = datetime.now(UTC).replace(microsecond=0) + timedelta(days=3)
AVERAGE = {"H": 2.0, "D": 3.4, "A": 4.0}


@pytest.fixture()
def match(db_session):
    _seed_matches(db_session, n_rounds=26)
    fixture = ingest_upcoming_fixture(
        db_session,
        UpcomingFixtureRecord(
            "EPL", SEASON, KICKOFF, "Synth A", "Synth B", "synth:next",
            odds_1x2={"Market Average": AVERAGE, "Bet365": {"H": 1.95, "D": 3.3, "A": 3.9}},
            odds_captured_at=datetime.now(UTC),
        ),
    )  # fmt: skip
    db_session.flush()
    run_analysis_for_match(db_session, fixture.id, odds_provider=_NoOpOddsProvider())
    db_session.flush()
    return fixture


@pytest.fixture()
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    yield TestClient(app, base_url="http://127.0.0.1:8000")
    app.dependency_overrides.clear()


def _prediction(
    db, match, code: str, category=None, line: float | None = None, team_id: int | None = None
) -> Prediction:
    """1X2 and over/under 2.5 unless told otherwise."""
    if category is None:
        over_under = code in ("OVER", "UNDER")
        category = MarketCategory.TOTAL_GOALS if over_under else MarketCategory.MATCH_RESULT
        line = 2.5 if over_under else None
    return db.scalar(
        select(Prediction)
        .join(MarketOutcome, MarketOutcome.id == Prediction.market_outcome_id)
        .join(Market, Market.id == MarketOutcome.market_id)
        .join(AnalysisVersion, AnalysisVersion.id == Prediction.analysis_version_id)
        .where(
            Market.match_id == match.id,
            Market.category == category,
            Market.line.is_not_distinct_from(line),
            Market.team_id.is_not_distinct_from(team_id),
            MarketOutcome.code == code,
            AnalysisVersion.is_current,
        )
    )


def _play(db, home_goals: int, away_goals: int) -> None:
    """The result arrives later, from the season file, with the closing odds."""
    ingest_historical_match(
        db,
        HistoricalMatchRecord(
            "EPL", SEASON, KICKOFF, "Synth A", "Synth B", home_goals, away_goals, None, None,
            closing_odds_1x2={"Market Average": AVERAGE, "Market Average (closing)": {"H": 1.8, "D": 3.6, "A": 4.8}},
            external_ref="synth:played",
        ),
    )  # fmt: skip
    db.flush()
    db.expire_all()


def test_every_price_is_kept_and_the_last_one_counts(db_session, match):
    home = _prediction(db_session, match, "HOME")
    save_odds(db_session, home.market_outcome_id, 21.0)  # typo
    save_odds(db_session, home.market_outcome_id, 2.1)

    assert [e.decimal_odds for e in db_session.scalars(select(EPlay24Odds).order_by(EPlay24Odds.id))] == [21.0, 2.1]
    (row,) = register(db_session)
    assert row.odds == 2.1
    assert row.value == pytest.approx(home.probability * 2.1 - 1)
    assert row.won is None and row.clv is None

    save_odds(db_session, home.market_outcome_id, None)
    assert register(db_session) == []


def test_only_plausible_positive_values_are_bets(db_session, match):
    for code, odds_for_value in (("HOME", 1.05), ("DRAW", 0.95), ("AWAY", 1.20)):
        p = _prediction(db_session, match, code)
        save_odds(db_session, p.market_outcome_id, odds_for_value / p.probability)
    rows = {r.outcome_label: r for r in register(db_session)}
    assert (rows["HOME"].is_bet, rows["HOME"].check_odds) == (True, False)
    assert (rows["DRAW"].is_bet, rows["DRAW"].check_odds) == (False, False)
    assert (rows["AWAY"].is_bet, rows["AWAY"].check_odds) == (False, True)


def test_a_price_without_market_reference_has_no_value(db_session, match):
    over = _prediction(db_session, match, "OVER")  # this fixture has no over/under odds
    save_odds(db_session, over.market_outcome_id, 5.0)
    (row,) = register(db_session)
    assert row.value is None and not row.is_bet and not row.check_odds


def test_result_and_clv_arrive_with_the_played_match(db_session, match):
    odds = {}
    for code in ("HOME", "DRAW"):
        p = _prediction(db_session, match, code)
        odds[code] = round(1.05 / p.probability, 2)
        save_odds(db_session, p.market_outcome_id, odds[code])
    before = {r.outcome_label: r.value for r in register(db_session)}

    _play(db_session, 2, 0)

    rows = {r.outcome_label: r for r in register(db_session)}
    closing = market_fair_probabilities({"HOME": 1.8, "DRAW": 3.6, "AWAY": 4.8}, ("HOME", "DRAW", "AWAY"))
    assert (rows["HOME"].won, rows["DRAW"].won) == (True, False)
    assert rows["HOME"].clv == pytest.approx(odds["HOME"] * closing["HOME"] - 1)
    assert {k: r.value for k, r in rows.items()} == before  # as it was when entered

    total = summarize(list(rows.values()))
    assert (total.count, total.settled) == (2, 2)
    assert total.profit == pytest.approx(odds["HOME"] - 2)
    assert total.roi == pytest.approx((odds["HOME"] - 2) / 2)
    assert total.roi_interval is None  # two bets say nothing


@pytest.mark.parametrize(
    ("category", "line", "home_team", "code", "won"),
    [
        (MarketCategory.DOUBLE_CHANCE, None, None, "DRAW_AWAY", True),
        (MarketCategory.DOUBLE_CHANCE, None, None, "HOME_DRAW", False),
        (MarketCategory.TOTAL_GOALS, 3.5, None, "UNDER", True),
        (MarketCategory.TOTAL_GOALS, 1.5, None, "UNDER", False),
        (MarketCategory.BOTH_TEAMS_TO_SCORE, None, None, "YES", True),
        (MarketCategory.TEAM_GOALS, 1.5, True, "OVER", False),
        (MarketCategory.TEAM_GOALS, 1.5, False, "OVER", True),
    ],
)
def test_every_goals_market_is_settled(db_session, match, category, line, home_team, code, won):
    team_id = {None: None, True: match.home_team_id, False: match.away_team_id}[home_team]
    p = _prediction(db_session, match, code, category, line, team_id)
    save_odds(db_session, p.market_outcome_id, 1.9)
    _play(db_session, 1, 2)
    (row,) = register(db_session)
    assert row.won is won
    assert row.clv is None  # nobody publishes closing odds for these


def test_no_price_after_kickoff(db_session, match):
    home = _prediction(db_session, match, "HOME")
    with pytest.raises(OddsNotAccepted, match="già iniziata"):
        save_odds(db_session, home.market_outcome_id, 2.0, now=KICKOFF)


def test_typed_prices_never_reach_the_model(db_session, match):
    home = _prediction(db_session, match, "HOME")
    before = (home.probability, home.model_probability, home.market_probability)
    save_odds(db_session, home.market_outcome_id, 50.0)
    run_analysis_for_match(db_session, match.id, odds_provider=_NoOpOddsProvider())
    again = _prediction(db_session, match, "HOME")
    assert again.id != home.id
    assert (again.probability, again.model_probability, again.market_probability) == before


def test_api_round_trip(db_session, match, client):
    home = _prediction(db_session, match, "HOME")
    url, body = "/eplay24/odds", {"market_outcome_id": home.market_outcome_id, "odds": 2.05}
    saved = client.post(url, json=body)
    assert saved.status_code == 200 and saved.json()["entered_at"]

    levels = client.get(f"/matches/{match.id}").json()["risk_levels"]
    selections = [s for level in levels if level["main"] for s in (level["main"], *level["alternatives"])]
    shown = {s["eplay24_odds"] for s in selections if s["market_outcome_id"] == home.market_outcome_id}
    assert shown == {2.05}

    page = client.get("/eplay24/register").json()
    assert [(r["outcome_label"], r["odds"]) for r in page["rows"]] == [("HOME", 2.05)]
    assert page["everything"]["count"] == 1

    assert client.post(url, json=body | {"odds": 1.0}).status_code == 422
    assert client.post(url, json=body | {"market_outcome_id": 999_999_999}).status_code == 409


def test_played_matches_leave_the_table(db_session, match, client):
    assert match.id in [m["id"] for m in client.get("/matches").json()]
    _play(db_session, 1, 1)
    assert match.id not in [m["id"] for m in client.get("/matches").json()]
