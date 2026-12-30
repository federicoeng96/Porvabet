"""Prices typed in by hand on several sites and the register of simulated bets."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.deps import get_db
from app.engine.decision.analysis_runner import run_analysis_for_match
from app.engine.decision.bet_register import (
    OddsNotAccepted,
    best_price,
    register,
    save_odds,
    summarize,
)
from app.engine.decision.bookmakers import set_active
from app.engine.decision.final_probability import market_fair_probabilities
from app.engine.decision.typed_prices import last_odds
from app.ingestion.match_ingestion import ingest_historical_match, ingest_upcoming_fixture
from app.main import app
from app.models.bookmaker import Bookmaker, TypedOdds
from app.models.enums import MarketCategory
from app.models.market import Market, MarketOutcome
from app.models.prediction import AnalysisVersion, Prediction
from app.providers.base.dto import HistoricalMatchRecord, UpcomingFixtureRecord
from tests.test_analysis_runner import _seed_matches
from tests.test_matches_api import _NoOpOddsProvider, _seed_matches_with_count_stats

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


def judged(prediction: Prediction) -> float:
    """What a price is judged with when no other site has the line."""
    return prediction.probability if prediction.market_probability is None else prediction.market_probability


def site(db, name: str = "ePlay24") -> int:
    return db.scalar(select(Bookmaker.id).where(Bookmaker.name == name))


def type_odds(db, outcome_id: int, odds: float | None, name: str = "ePlay24", **kwargs) -> TypedOdds:
    return save_odds(db, outcome_id, site(db, name), odds, **kwargs)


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
    type_odds(db_session, home.market_outcome_id, 21.0)  # typo
    type_odds(db_session, home.market_outcome_id, 2.1)

    assert [e.decimal_odds for e in db_session.scalars(select(TypedOdds).order_by(TypedOdds.id))] == [21.0, 2.1]
    (row,) = register(db_session)
    assert row.odds == 2.1
    assert row.value == pytest.approx(home.market_probability * 2.1 - 1)
    assert row.won is None and row.clv is None

    type_odds(db_session, home.market_outcome_id, None)
    assert register(db_session) == []


def test_the_register_keeps_green_yellow_and_red_prices_apart(db_session, match, client):
    for code, returned in (("HOME", 1.05), ("DRAW", 0.98), ("AWAY", 0.90), ("OVER", 1.04), ("UNDER", 1.20)):
        p = _prediction(db_session, match, code)
        type_odds(db_session, p.market_outcome_id, returned / judged(p))
    _play(db_session, 2, 0)

    page = client.get("/register").json()
    rows = {r["outcome_label"]: r for r in page["rows"]}
    assert {code: r["grade"] for code, r in rows.items() if not r["check_odds"]} == {
        "HOME": "GREEN", "DRAW": "YELLOW", "AWAY": "GREY", "OVER": "MODEL",
    }  # fmt: skip
    # This fixture has no over/under odds: not verified, but checked for typos like the others.
    assert {code for code, r in rows.items() if not r["verified"]} == {"OVER", "UNDER"}
    assert rows["UNDER"]["check_odds"] and rows["UNDER"]["value"] == pytest.approx(0.20)

    counts = {grade: (s["count"], s["settled"]) for grade, s in page["grades"].items()}
    assert counts == {"GREEN": (1, 1), "YELLOW": (1, 1), "GREY": (1, 1), "MODEL": (1, 1)}
    assert page["everything"]["count"] == 4  # the price to check is in no total
    green = page["grades"]["GREEN"]
    assert green["profit"] == pytest.approx(rows["HOME"]["odds"] - 1)  # home won, over 2.5 lost
    assert page["grades"]["MODEL"]["profit"] == page["grades"]["GREY"]["profit"] == -1
    assert page["everything"]["observed"] == 0.25


def test_result_and_clv_arrive_with_the_played_match(db_session, match):
    odds = {}
    for code in ("HOME", "DRAW"):
        p = _prediction(db_session, match, code)
        odds[code] = round(1.05 / p.probability, 2)
        type_odds(db_session, p.market_outcome_id, odds[code])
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
    type_odds(db_session, p.market_outcome_id, 1.9)
    _play(db_session, 1, 2)
    (row,) = register(db_session)
    assert row.won is won
    assert row.clv is None  # nobody publishes closing odds for these


# With 7 corners to 4, 1 card to 2, 15 shots to 9 and 3 on target to 4.
SETTLED = {
    "Over/Under 9.5 corner": True,
    "Corner Count A Over/Under 6.5": True,
    "Corner Count B Over/Under 4.5": False,
    "Over/Under 3.5 cartellini": False,
    "Cartellini Count B Over/Under 1.5": True,
    "Over/Under 24.5 falli": None,
    "Over/Under 23.5 tiri": True,
    "Over/Under 24.5 tiri": False,
    "Tiri Count A Over/Under 14.5": True,
    "Tiri Count B Over/Under 9.5": False,
    "Tiri in porta Count A Over/Under 3.5": False,
    "Tiri in porta Count B Over/Under 3.5": True,
}


def test_corners_cards_fouls_and_shots_are_settled_from_the_match_statistics(db_session, client):
    _seed_matches_with_count_stats(db_session, n_rounds=26)
    fixture = UpcomingFixtureRecord("EPL", SEASON, KICKOFF, "Count A", "Count B", "count:next")
    match = ingest_upcoming_fixture(db_session, fixture)
    db_session.flush()
    run_analysis_for_match(db_session, match.id, odds_provider=_NoOpOddsProvider())
    db_session.flush()

    def estimates():
        markets = client.get(f"/matches/{match.id}").json()["markets"]
        return [o for m in markets if m["label"] in SETTLED for o in m["outcomes"]]

    assert len(estimates()) == 2 * len(SETTLED)
    typed = {}
    for e in estimates():  # good prices on the over, bad ones on the under
        returned = 1.05 if e["outcome_label"] == "OVER" else 0.9
        typed[e["market_outcome_id"]] = max(1.01, returned / e["probability"])
        outcome_id = e["market_outcome_id"]
        payload = {"market_outcome_id": outcome_id, "bookmaker_id": site(db_session), "odds": typed[outcome_id]}
        assert client.post("/register/odds", json=payload).status_code == 200
    assert {e["market_outcome_id"]: [p["odds"] for p in e["prices"]] for e in estimates()} == {
        outcome_id: [odds] for outcome_id, odds in typed.items()
    }
    assert all(not r.verified and r.won is None for r in register(db_session))

    # Fouls are missing from the file.
    ingest_historical_match(
        db_session,
        HistoricalMatchRecord(
            "EPL", SEASON, KICKOFF, "Count A", "Count B", 1, 0, None, None,
            home_corners=7, away_corners=4, home_yellow_cards=1, away_yellow_cards=2,
            home_shots=15, away_shots=9, home_shots_on_target=3, away_shots_on_target=4,
            home_red_cards=0, away_red_cards=0, external_ref="count:played",
        ),
    )  # fmt: skip
    db_session.flush()
    db_session.expire_all()
    won = {(r.market_label, r.outcome_label): r.won for r in register(db_session)}
    assert {label: won[label, "OVER"] for label in SETTLED} == SETTLED
    assert {label: won[label, "UNDER"] for label in SETTLED} == {
        label: None if over is None else not over for label, over in SETTLED.items()
    }

    page = client.get("/register").json()
    by_family = {f["family"]: f for f in page["families"]}
    assert list(by_family) == ["RESULT", "GOALS", "CORNERS", "CARDS", "FOULS", "SHOTS"]
    counts = {name: (f["everything"]["count"], f["everything"]["settled"]) for name, f in by_family.items()}
    assert counts == {
        "RESULT": (0, 0), "GOALS": (0, 0), "CORNERS": (6, 6), "CARDS": (4, 4), "FOULS": (2, 0), "SHOTS": (12, 12),
    }  # fmt: skip
    shots = by_family["SHOTS"]
    # Over and under of the same lines.
    assert shots["everything"]["predicted"] == shots["everything"]["observed"] == pytest.approx(0.5)
    rows = [r for r in page["rows"] if r["family"] == "SHOTS"]
    assert shots["everything"]["profit"] == pytest.approx(sum(r["odds"] * r["won"] - 1 for r in rows))
    green = [r for r in rows if r["value"] > 0]
    assert {r["grade"] for r in green} == {"MODEL"}  # nobody publishes these prices
    assert shots["with_advantage"]["count"] == len(green) >= 6
    assert shots["with_advantage"]["observed"] == pytest.approx(sum(r["won"] for r in green) / len(green))


def test_no_price_after_kickoff(db_session, match):
    home = _prediction(db_session, match, "HOME")
    with pytest.raises(OddsNotAccepted, match="già iniziata"):
        type_odds(db_session, home.market_outcome_id, 2.0, now=KICKOFF)


def test_typed_prices_never_reach_the_model(db_session, match):
    home = _prediction(db_session, match, "HOME")
    before = (home.probability, home.model_probability, home.market_probability)
    type_odds(db_session, home.market_outcome_id, 50.0)
    run_analysis_for_match(db_session, match.id, odds_provider=_NoOpOddsProvider())
    again = _prediction(db_session, match, "HOME")
    assert again.id != home.id
    assert (again.probability, again.model_probability, again.market_probability) == before


def test_api_round_trip(db_session, match, client):
    home = _prediction(db_session, match, "HOME")
    eplay24, sisal, betsson = (site(db_session, name) for name in ("ePlay24", "Sisal", "Betsson"))
    url, body = "/register/odds", {"market_outcome_id": home.market_outcome_id, "bookmaker_id": eplay24, "odds": 2.05}
    saved = client.post(url, json=body)
    assert saved.status_code == 200 and saved.json()["entered_at"]
    assert client.post(url, json=body | {"bookmaker_id": sisal, "odds": 2.12}).status_code == 200
    not_there = client.post(url, json=body | {"bookmaker_id": betsson, "odds": None, "offered": False})
    assert (not_there.json()["odds"], not_there.json()["offered"]) == (None, False)

    markets = client.get(f"/matches/{match.id}").json()["markets"]
    outcomes = [o for m in markets for o in m["outcomes"]]
    (shown,) = [o["prices"] for o in outcomes if o["market_outcome_id"] == home.market_outcome_id]
    assert [(p["bookmaker_id"], p["odds"]) for p in shown] == [(eplay24, 2.05), (sisal, 2.12), (betsson, None)]

    # One bet for each selection, on the site that pays best.
    page = client.get("/register").json()
    assert [(r["outcome_label"], r["odds"], r["bookmaker"]) for r in page["rows"]] == [("HOME", 2.12, "Sisal")]
    assert page["everything"]["count"] == 1

    assert client.post(url, json=body | {"odds": 1.0}).status_code == 422
    assert client.post(url, json=body | {"market_outcome_id": 999_999_999}).status_code == 409
    assert client.post(url, json=body | {"bookmaker_id": 999_999_999}).status_code == 409


def test_the_best_price_is_the_highest_one_that_can_be_believed(db_session, match):
    home = _prediction(db_session, match, "HOME")
    fair = home.fair_odds
    prices = {"ePlay24": 0.95 * fair, "Sisal": 1.01 * fair, "Betsson": 10 * fair}  # the last is a typo
    for name, odds in prices.items():
        type_odds(db_session, home.market_outcome_id, odds, name)
    entries = last_odds(db_session, [home.market_outcome_id])[home.market_outcome_id]
    assert best_price(entries).decimal_odds == prices["Sisal"]
    assert best_price([e for e in entries if e.decimal_odds == prices["Betsson"]]).decimal_odds == prices["Betsson"]
    assert best_price([]) is None

    # A site turned off counts only in the register, which never changes for that.
    set_active(db_session, db_session.get(Bookmaker, site(db_session, "Sisal")), False)
    entries = last_odds(db_session, [home.market_outcome_id])[home.market_outcome_id]
    assert best_price(entries).decimal_odds == prices["ePlay24"]
    assert [(r.bookmaker, r.odds) for r in register(db_session)] == [("Sisal", prices["Sisal"])]


def test_played_matches_leave_the_table(db_session, match, client):
    assert match.id in [m["id"] for m in client.get("/matches").json()]
    _play(db_session, 1, 1)
    assert match.id not in [m["id"] for m in client.get("/matches").json()]
