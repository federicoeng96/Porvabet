"""Slips saved as simulated bets: frozen when saved, settled from the results."""

import importlib.util
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.config import settings
from app.engine.decision.analysis_runner import run_analysis_for_match
from app.engine.decision.slip_register import saved_slips
from app.ingestion.match_ingestion import ingest_historical_match, ingest_upcoming_fixture
from app.models.enums import MarketCategory
from app.models.prediction import Prediction
from app.models.slip import SimulatedSlip, SimulatedSlipLeg
from app.providers.base.dto import HistoricalMatchRecord, UpcomingFixtureRecord
from tests.test_analysis_runner import _seed_matches
from tests.test_bet_register import (  # noqa: F401
    AVERAGE,
    KICKOFF,
    SEASON,
    _prediction,
    client,
    judged,
    site,
    type_odds,
)
from tests.test_matches_api import _NoOpOddsProvider

PAIRS = {"first": ("Synth A", "Synth B"), "second": ("Synth C", "Synth D")}


@pytest.fixture()
def matches(db_session):
    _seed_matches(db_session, n_rounds=26)
    out = {}
    for name, (home, away) in PAIRS.items():
        out[name] = ingest_upcoming_fixture(
            db_session,
            UpcomingFixtureRecord(
                "EPL", SEASON, KICKOFF, home, away, f"synth:{name}",
                odds_1x2={"Market Average": AVERAGE}, odds_captured_at=datetime.now(UTC),
            ),
        )  # fmt: skip
    db_session.flush()
    for match in out.values():
        run_analysis_for_match(db_session, match.id, odds_provider=_NoOpOddsProvider())
    db_session.flush()
    return out


def _play(db, name: str, home_goals: int, away_goals: int) -> None:
    home, away = PAIRS[name]
    ingest_historical_match(
        db,
        HistoricalMatchRecord(
            "EPL", SEASON, KICKOFF, home, away, home_goals, away_goals, None, None, external_ref=f"played:{name}"
        ),
    )
    db.flush()
    db.expire_all()


def _leg(prediction: Prediction, odds: float | None) -> dict:
    return {
        "market_outcome_id": prediction.market_outcome_id,
        "odds": prediction.typical_odds if odds is None else odds,
        "typed": odds is not None,
        "probability": judged(prediction),
    }


def _save(client, legs, stake=10.0, bookmaker="ePlay24"):  # noqa: F811
    sites = {s["name"]: s["id"] for s in client.get("/bookmakers").json()} | {None: None}
    body = {"stake": stake, "bookmaker_id": sites[bookmaker], "legs": legs}
    return client.post("/register/slips", json=body)


def test_a_winning_slip_pays_the_product_of_its_odds(db_session, matches, client):  # noqa: F811
    home = _prediction(db_session, matches["first"], "HOME")
    over = _prediction(db_session, matches["second"], "OVER")
    saved = _save(client, [_leg(home, 2.1), _leg(over, 1.8)], stake=12.5)
    assert saved.status_code == 200
    slip = saved.json()
    assert slip["odds"] == pytest.approx(2.1 * 1.8)
    assert slip["probability"] == pytest.approx(home.market_probability * over.probability)
    assert (slip["won"], slip["profit"]) == (None, None)

    _play(db_session, "first", 2, 0)
    page = client.get("/register/slips").json()
    assert [leg["won"] for leg in page["slips"][0]["legs"]] == [True, None]
    assert (page["slips"][0]["won"], page["settled"], page["profit"]) == (None, 0, 0)

    _play(db_session, "second", 2, 2)
    page = client.get("/register/slips").json()
    assert page["slips"][0]["won"] is True
    assert page["slips"][0]["profit"] == pytest.approx(12.5 * 2.1 * 1.8 - 12.5, abs=0.006)
    assert (page["settled"], page["staked"], page["profit"]) == (1, 12.5, page["slips"][0]["profit"])


def test_one_lost_selection_loses_the_whole_slip_at_once(db_session, matches, client):  # noqa: F811
    legs = [_leg(_prediction(db_session, m, "HOME"), 2.0) for m in matches.values()]
    _save(client, legs)
    _play(db_session, "first", 0, 1)
    (slip,) = client.get("/register/slips").json()["slips"]
    assert (slip["won"], slip["profit"]) == (False, -10)
    assert [leg["won"] for leg in slip["legs"]] == [False, None]


def test_a_saved_slip_never_changes(db_session, matches, client, monkeypatch):  # noqa: F811
    home = _prediction(db_session, matches["first"], "HOME")
    over = _prediction(db_session, matches["second"], "OVER")
    _save(client, [_leg(home, 2.1), _leg(over, None)])
    before = client.get("/register/slips").json()

    type_odds(db_session, home.market_outcome_id, 3.5)
    type_odds(db_session, over.market_outcome_id, 3.5)
    monkeypatch.setattr(settings, "market_ratings_enabled", False)
    monkeypatch.setattr(settings, "typical_margin", 0.2)
    _play(db_session, "second", 5, 5)  # other data for the model
    run_analysis_for_match(db_session, matches["first"].id, odds_provider=_NoOpOddsProvider())
    db_session.flush()
    db_session.expire_all()

    after = client.get("/register/slips").json()
    for leg in before["slips"][0]["legs"] + after["slips"][0]["legs"]:
        del leg["won"], leg["played"]
    assert after == before
    # No way to change or remove one from outside either.
    assert client.delete("/register/slips").status_code == 405
    assert client.put("/register/slips", json={}).status_code == 405


def test_slips_and_single_bets_are_kept_apart(db_session, matches, client):  # noqa: F811
    home = _prediction(db_session, matches["first"], "HOME")
    _save(client, [_leg(home, 2.1)])
    assert client.get("/register").json()["rows"] == []
    type_odds(db_session, home.market_outcome_id, 2.2)
    assert client.get("/register").json()["everything"]["count"] == 1
    assert len(client.get("/register/slips").json()["slips"]) == 1


def test_the_advantage_of_the_slip_and_of_each_selection(db_session, matches, client):  # noqa: F811
    good = _prediction(db_session, matches["first"], "HOME")
    bad = _prediction(db_session, matches["second"], "OVER", MarketCategory.TOTAL_GOALS, 3.5)
    slip = _save(client, [_leg(good, 1.05 / good.market_probability), _leg(bad, 0.9 / bad.probability)]).json()
    assert [(leg["value"], leg["grade"], leg["verified"]) for leg in slip["legs"]] == [
        (pytest.approx(0.05), "GREEN", True),
        (pytest.approx(-0.1), "GREY", False),
    ]
    assert slip["value"] == pytest.approx(1.05 * 0.9 - 1)


@pytest.fixture()
def no_average(db_session, matches):
    """A match without any reference odds."""
    match = ingest_upcoming_fixture(
        db_session, UpcomingFixtureRecord("EPL", SEASON, KICKOFF, "Synth B", "Synth A", "synth:third")
    )
    db_session.flush()
    run_analysis_for_match(db_session, match.id, odds_provider=_NoOpOddsProvider())
    db_session.flush()
    return match


def test_a_result_without_a_market_average_is_not_verified(
    db_session, matches, no_average, client  # noqa: F811
):
    with_average = _prediction(db_session, matches["first"], "HOME")
    result = _prediction(db_session, no_average, "HOME")
    over = _prediction(db_session, matches["second"], "OVER")  # these matches have 1X2 odds only
    _save(client, [_leg(with_average, 2.1), _leg(result, 2.1), _leg(over, 1.8)])
    (slip,) = client.get("/register/slips").json()["slips"]
    assert [leg["verified"] for leg in slip["legs"]] == [True, False, False]


def test_the_slips_already_saved_get_what_the_analysis_of_that_moment_said(
    db_session, matches, no_average, client  # noqa: F811
):
    legs = [_prediction(db_session, m, "HOME") for m in (matches["first"], no_average, matches["second"])]
    over_3_5 = _prediction(db_session, matches["second"], "OVER", MarketCategory.TOTAL_GOALS, 3.5)
    _save(client, [_leg(prediction, 2.1) for prediction in legs])
    _save(client, [_leg(over_3_5, 2.1)])
    # At that time the final probability was saved, and not the market's.
    shown = {p.market_outcome_id: p.probability for p in (*legs, over_3_5)}
    for leg in db_session.scalars(select(SimulatedSlipLeg)):
        leg.probability = shown[leg.market_outcome_id]
    # Later analyses don't count, and without the one of that moment nothing is made up.
    legs[2].probability += 0.01
    over_3_5.probability += 0.01
    db_session.flush()
    for match in (matches["first"], no_average):
        run_analysis_for_match(db_session, match.id, odds_provider=_NoOpOddsProvider())
    db_session.flush()
    for match, value in ((matches["first"], None), (no_average, 0.5)):
        _prediction(db_session, match, "HOME").market_probability = value
    db_session.flush()

    path = Path(__file__).parents[1] / "alembic/versions/a9d2e6f41b73_slip_leg_verified.py"
    spec = importlib.util.spec_from_file_location("slip_leg_verified", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    db_session.execute(text("UPDATE simulated_slip_legs SET verified = NULL"))
    db_session.execute(text(migration.RECOVER))
    db_session.expire_all()
    only_over_3_5, slip = client.get("/register/slips").json()["slips"]
    assert [leg["verified"] for leg in slip["legs"]] == [True, False, None]
    assert [leg["verified"] for leg in only_over_3_5["legs"]] == [False]  # there is never an average


def test_without_a_typed_price_the_typical_one_is_saved_with_its_source(
    db_session, matches, client  # noqa: F811
):
    average = _prediction(db_session, matches["first"], "HOME")
    estimated = _prediction(db_session, matches["second"], "OVER", MarketCategory.TOTAL_GOALS, 3.5)
    legs = _save(client, [_leg(average, None), _leg(estimated, None)]).json()["legs"]
    assert [(leg["odds"], leg["odds_source"]) for leg in legs] == [
        (2.0, "Market Average"),
        (estimated.typical_odds, "stimata"),
    ]


def test_the_site_of_the_slip_is_saved_with_it(db_session, matches, client):  # noqa: F811
    home = _prediction(db_session, matches["first"], "HOME")
    over = _prediction(db_session, matches["second"], "OVER")
    slip = _save(client, [_leg(home, 2.1), _leg(over, None)], bookmaker="Sisal").json()
    assert (slip["bookmaker"], [leg["odds_source"] for leg in slip["legs"]]) == ("Sisal", ["Sisal", "stimata"])
    # What the site usually pays, learned from its other prices, is still an estimate.
    usually = _leg(over, None) | {"odds": 1.55}
    (_, leg) = _save(client, [_leg(home, 2.1), usually], bookmaker="Sisal").json()["legs"]
    assert (leg["odds"], leg["odds_source"]) == (1.55, "stimata")
    # With typical prices only it was not played anywhere.
    assert _save(client, [_leg(home, None)], bookmaker="Sisal").json()["bookmaker"] is None
    # Prices of nobody.
    assert _save(client, [_leg(home, 2.1)], bookmaker=None).status_code == 409
    client.patch(f"/bookmakers/{site(db_session, 'Sisal')}", json={"active": False})
    assert client.get("/register/slips").json()["slips"][-1]["bookmaker"] == "Sisal"


def test_what_cannot_be_saved(db_session, matches, client):  # noqa: F811
    home = _prediction(db_session, matches["first"], "HOME")
    over = _prediction(db_session, matches["first"], "OVER")
    same_match = _save(client, [_leg(home, 2.0), _leg(over, 1.9)])
    assert same_match.status_code == 409 and "una sola selezione" in same_match.json()["detail"]
    old_page = _save(client, [_leg(home, 2.0) | {"probability": home.probability - 0.01}])
    assert old_page.status_code == 409 and "ricaricala" in old_page.json()["detail"]
    assert _save(client, []).status_code == 422
    assert _save(client, [_leg(home, 2.0)], stake=0).status_code == 422

    matches["first"].kickoff_utc = datetime.now(UTC)
    db_session.flush()
    started = _save(client, [_leg(_prediction(db_session, matches["second"], "HOME"), 2.0), _leg(home, 2.0)])
    assert started.status_code == 409 and "Synth A – Synth B è già iniziata" in started.json()["detail"]
    assert saved_slips(db_session) == []
    assert db_session.query(SimulatedSlip).count() == 0
