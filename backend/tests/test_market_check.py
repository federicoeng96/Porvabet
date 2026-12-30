"""An advantage is one only if the market sees it: the other sites first, then the average
odds, never our model alone."""

import pytest
from sqlalchemy import select

from app.engine.decision.analysis_runner import run_analysis_for_match
from app.engine.decision.bet_register import register
from app.engine.decision.market_check import check_outcomes
from app.engine.statistical.market_ratings import remove_margin
from app.ingestion.match_ingestion import ingest_upcoming_fixture
from app.models.bookmaker import Bookmaker
from app.models.enums import MarketCategory
from app.models.market import Market, MarketOutcome
from app.models.prediction import Prediction
from app.providers.base.dto import UpcomingFixtureRecord
from app.schemas.analysis import MarketViewOut
from tests.test_bet_register import (  # noqa: F401
    KICKOFF,
    SEASON,
    _prediction,
    client,
    match,
    site,
    type_odds,
)
from tests.test_matches_api import _NoOpOddsProvider, _seed_matches_with_count_stats
from tests.test_price_import import do_import, line


@pytest.fixture()
def corners(db_session):
    """Under 11.5 corners as it was on 30/12/2026 in Coventry – Brentford: 75% for the model."""
    _seed_matches_with_count_stats(db_session, 26)
    fixture = ingest_upcoming_fixture(
        db_session, UpcomingFixtureRecord("EPL", SEASON, KICKOFF, "Count A", "Count B", "count:next")
    )
    db_session.flush()
    run_analysis_for_match(db_session, fixture.id, odds_provider=_NoOpOddsProvider())
    under, over = (_prediction(db_session, fixture, c, MarketCategory.CORNERS, 11.5) for c in ("UNDER", "OVER"))
    under.probability = under.model_probability = 0.75
    over.probability = over.model_probability = 0.25
    db_session.flush()
    return under


def _line(name: str, under: str, over: str | None = None) -> list[str]:
    odds = [("UNDER", under)] + ([("OVER", over)] if over else [])
    return [
        line(code, o, name=name, market="CORNER_TOTALI", number="11.5", home="Count A", away="Count B")
        for code, o in odds
    ]


def test_coventry_brentford_is_not_green(db_session, corners, client):  # noqa: F811
    """The price that was green: 1.37 on ePlay24, when Sisal had 1.42 and 2.60."""
    do_import(db_session, *_line("ePlay24", "1.37"), *_line("Sisal", "1.42", "2.60"))
    check = check_outcomes(db_session, [corners.market_outcome_id])[corners.market_outcome_id]
    assert check.probability(site(db_session), None) is None  # one other site doesn't confirm a price
    assert 0.65 < check.market(None) < 0.67  # but it says how far the model is
    assert check.is_far(0.75, None)

    type_odds(db_session, corners.market_outcome_id, 1.37)
    [row] = register(db_session)
    assert (row.grade, row.verified) == ("MODEL", False)
    assert row.value == pytest.approx(0.75 * 1.37 - 1) and row.value > 0


def test_with_two_other_sites_the_advantage_is_the_market_s(db_session, corners, client):  # noqa: F811
    do_import(db_session, *_line("Sisal", "1.42", "2.60"), *_line("Betsson", "1.40", "2.65"))
    answer = client.post(
        "/register/odds",
        json={"market_outcome_id": corners.market_outcome_id, "bookmaker_id": site(db_session), "odds": 1.37},
    ).json()
    view = answer["line"][str(corners.market_outcome_id)]
    checks = {c["bookmaker_id"]: c for c in view["checks"]}
    # Sisal is judged on Betsson and ePlay24, which has no over: one site is not enough.
    assert set(checks) == {None} | {b.id for b in db_session.scalars(select(Bookmaker))} - {
        site(db_session, "Sisal"), site(db_session, "Betsson"),
    }  # fmt: skip
    lines = ((1.42, 2.60), (1.40, 2.65))
    proportional = sum(1 / u / (1 / u + 1 / o) for u, o in lines) / 2
    power = sum(remove_margin([u, o])[0] for u, o in lines) / 2
    mine = checks[site(db_session)]
    assert mine["others"] == 2 and mine["probability"] == pytest.approx(min(proportional, power))
    assert view["probability"] == pytest.approx((proportional + power) / 2) and view["model_is_far"]

    [row] = register(db_session)
    assert (row.grade, row.verified) == ("GREY", True)
    assert row.value == pytest.approx(mine["probability"] * 1.37 - 1) and row.value < 0
    assert row.probability == 0.75  # "Previsto" stays the model's: it is what the register checks


def test_a_price_above_the_market_is_green(db_session, corners, client):  # noqa: F811
    do_import(db_session, *_line("Sisal", "1.42", "2.60"), *_line("Betsson", "1.40", "2.65"))
    type_odds(db_session, corners.market_outcome_id, 1.60)
    [row] = register(db_session)
    assert (row.grade, row.verified) == ("GREEN", True) and 0 < row.value < 0.75 * 1.60 - 1


def test_the_page_gets_the_market_with_the_prices(db_session, corners, client):  # noqa: F811
    assert _find(db_session, client, corners)["market"] == MarketViewOut().model_dump()
    do_import(db_session, *_line("Sisal", "1.42", "2.60"))
    alone = _find(db_session, client, corners)["market"]
    assert alone["checks"] == [] and alone["model_is_far"] and 0.65 < alone["probability"] < 0.67


def test_the_average_odds_judge_where_no_two_sites_do(db_session, match, client):  # noqa: F811
    home = _prediction(db_session, match, "HOME")
    assert home.probability != home.market_probability
    # An advantage for our blend of model and market, not for the market.
    low, high = sorted((home.probability, home.market_probability))
    odds = 2 / (low + high)
    type_odds(db_session, home.market_outcome_id, odds)
    [row] = register(db_session)
    assert row.verified and row.value == pytest.approx(home.market_probability * odds - 1)
    assert row.grade == ("GREEN" if home.market_probability == high else "YELLOW")
    assert _find(db_session, client, home)["market"]["probability"] == home.market_probability


def test_five_points_exactly_are_not_far(db_session, corners):
    do_import(db_session, *_line("Sisal", "1.90", "1.90"))
    check = check_outcomes(db_session, [corners.market_outcome_id])[corners.market_outcome_id]
    assert check.market(None) == pytest.approx(0.5)
    assert not check.is_far(0.55, None) and check.is_far(0.551, None) and check.is_far(0.449, None)
    assert not check.is_far(None, None)
    # One site against the average of all the bookmakers: the average counts.
    assert check.market(0.7) == 0.7


def test_a_site_turned_off_judges_nothing_on_the_page_but_stays_in_the_register(
    db_session, corners, client  # noqa: F811
):
    do_import(db_session, *_line("Sisal", "1.42", "2.60"), *_line("Betsson", "1.40", "2.65"))
    type_odds(db_session, corners.market_outcome_id, 1.37)
    db_session.get(Bookmaker, site(db_session, "Sisal")).active = False
    db_session.flush()
    assert _find(db_session, client, corners)["market"]["checks"] == []
    assert register(db_session)[0].verified


def test_a_slip_is_saved_with_the_probability_of_the_market(db_session, corners, client):  # noqa: F811
    do_import(db_session, *_line("Sisal", "1.42", "2.60"), *_line("Betsson", "1.40", "2.65"))
    type_odds(db_session, corners.market_outcome_id, 1.37)
    checks = check_outcomes(db_session, [corners.market_outcome_id])[corners.market_outcome_id]
    leg = {"market_outcome_id": corners.market_outcome_id, "odds": 1.37, "typed": True}

    def save(probability: float):
        body = {"stake": 10, "bookmaker_id": site(db_session), "legs": [leg | {"probability": probability}]}
        return client.post("/register/slips", json=body)

    assert save(0.75).status_code == 409  # a page opened before the other prices
    slip = save(checks.probability(site(db_session), None)).json()
    assert slip["value"] < 0 and [(x["grade"], x["verified"]) for x in slip["legs"]] == [("GREY", True)]


def _find(db, client, prediction: Prediction) -> dict:  # noqa: F811
    match_id = db.scalar(
        select(Market.match_id)
        .join(MarketOutcome, MarketOutcome.market_id == Market.id)
        .where(MarketOutcome.id == prediction.market_outcome_id)
    )
    detail = client.get(f"/matches/{match_id}").json()
    return next(
        o
        for market in detail["markets"]
        for o in market["outcomes"]
        if o["market_outcome_id"] == prediction.market_outcome_id
    )
