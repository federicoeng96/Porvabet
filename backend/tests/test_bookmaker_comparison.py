"""What each site usually pays, from the prices typed in."""

import pytest
from sqlalchemy import select

from app.engine.decision.analysis_runner import run_analysis_for_match
from app.engine.decision.bookmaker_comparison import (
    EVERYTHING,
    MIN_PRICES,
    TEAM_CORNERS,
    compare_bookmakers,
)
from app.ingestion.match_ingestion import ingest_upcoming_fixture
from app.models.enums import MarketCategory
from app.models.market import Market, MarketOutcome
from app.models.prediction import Prediction
from app.providers.base.dto import UpcomingFixtureRecord
from tests.test_bet_register import KICKOFF, SEASON, client, site, type_odds  # noqa: F401
from tests.test_matches_api import _NoOpOddsProvider, _seed_matches_with_count_stats

PAYS = {"ePlay24": 0.5, "Sisal": 0.95, "Betsson": 0.85}


@pytest.fixture()
def corners(db_session):
    """The predictions on the corners of one match: of the two teams together, and of one."""
    _seed_matches_with_count_stats(db_session, n_rounds=26)
    fixture = UpcomingFixtureRecord("EPL", SEASON, KICKOFF, "Count A", "Count B", "count:next")
    match = ingest_upcoming_fixture(db_session, fixture)
    db_session.flush()
    run_analysis_for_match(db_session, match.id, odds_provider=_NoOpOddsProvider())
    db_session.flush()
    rows = db_session.execute(
        select(Prediction, Market.team_id)
        .join(MarketOutcome, MarketOutcome.id == Prediction.market_outcome_id)
        .join(Market, Market.id == MarketOutcome.market_id)
        .where(Market.match_id == match.id, Market.category == MarketCategory.CORNERS)
        .order_by(Prediction.id)
    ).all()
    for i, (prediction, _) in enumerate(rows):  # the made-up matches give extreme ones
        prediction.probability = 0.4 + 0.01 * i
        prediction.fair_odds = 1 / prediction.probability
    db_session.flush()
    return [p for p, team in rows if team is None], [p for p, team in rows if team is not None]


def _family(db, name):
    (found,) = [c for c in compare_bookmakers(db) if c.family == name]
    return found


def _type(db, prediction, name, power):
    type_odds(db, prediction.market_outcome_id, prediction.fair_odds**power, name)


def test_the_usual_price_of_each_site_and_who_pays_best(db_session, corners):
    _, team = corners
    for name, power in PAYS.items():
        for i, prediction in enumerate(team[:MIN_PRICES]):
            _type(db_session, prediction, name, power + (0.1 if i % 2 else -0.1))
    found = _family(db_session, TEAM_CORNERS)
    ids = {name: site(db_session, name) for name in PAYS}
    assert found.best == [ids["Sisal"]]
    by_id = {s.bookmaker_id: s for s in found.sites}
    for name, power in PAYS.items():
        assert by_id[ids[name]].count == MIN_PRICES
        assert by_id[ids[name]].power == pytest.approx(power)
        assert by_id[ids[name]].typical_odds == pytest.approx(found.fair_odds**power, abs=0.006)

    # A typo is too good to be true: it counts for nothing.
    type_odds(db_session, team[0].market_outcome_id, 50, "ePlay24")
    assert {s.bookmaker_id: s.count for s in _family(db_session, TEAM_CORNERS).sites}[ids["ePlay24"]] == MIN_PRICES - 1
    # The totals are another family, but all of them count in the last row.
    assert [s.count for s in _family(db_session, "CORNERS").sites] == [0, 0, 0, 0]
    assert _family(db_session, EVERYTHING).best == [ids["Sisal"]]


def test_few_prices_say_nothing(db_session, corners):
    total, team = corners
    assert all(c.best == [] and c.fair_odds is None for c in compare_bookmakers(db_session))
    for prediction in team[:MIN_PRICES]:
        _type(db_session, prediction, "Sisal", 0.95)
    for prediction in team[: MIN_PRICES - 1]:
        _type(db_session, prediction, "ePlay24", 0.5)
    found = _family(db_session, TEAM_CORNERS)
    assert [(s.count, s.power is None) for s in found.sites] == [(9, True), (10, False), (0, True), (0, True)]
    assert found.best == []  # one site alone can't be the best

    _type(db_session, total[0], "ePlay24", 0.5)
    assert _family(db_session, TEAM_CORNERS).best == []
    assert _family(db_session, EVERYTHING).best == [site(db_session, "Sisal")]


def test_sites_that_pay_the_same(db_session, corners):
    _, team = corners
    for prediction in team[:MIN_PRICES]:
        for name in ("Betsson", "Sisal"):
            _type(db_session, prediction, name, 0.9)
    assert _family(db_session, TEAM_CORNERS).best == [site(db_session, "Sisal"), site(db_session, "Betsson")]


def test_the_table_of_the_site(db_session, corners, client):  # noqa: F811
    for prediction in corners[1][:MIN_PRICES]:
        _type(db_session, prediction, "Sisal", 0.95)
        _type(db_session, prediction, "Betsson", 0.85)
    client.patch(f"/bookmakers/{site(db_session, 'ePlay24')}", json={"active": False})
    body = client.get("/bookmakers/comparison").json()
    assert body["min_prices"] == 10
    assert [f["family"] for f in body["families"]] == [
        "RESULT", "GOALS", "CORNERS", "TEAM_CORNERS", "CARDS", "FOULS", "SHOTS", "ALL",
    ]  # fmt: skip
    assert [len(f["sites"]) for f in body["families"]] == [3] * 8

    match_id = client.get("/matches").json()[0]["id"]
    markets = client.get(f"/matches/{match_id}").json()["markets"]
    families = {m["label"]: {o["price_family"] for o in m["outcomes"]} for m in markets}
    assert families["Over/Under 9.5 corner"] == {"CORNERS"}
    assert families["Corner Count A Over/Under 5.5"] == {"TEAM_CORNERS"}
    assert families["Tiri Count A Over/Under 14.5"] == {"SHOTS"}
