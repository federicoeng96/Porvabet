"""The page "Errori di quota": what counts as out of line, on the user's own file and on
small made-up lines."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.engine.decision.bet_register import OddsNotAccepted
from app.engine.decision.price_errors import (
    SignalGrade,
    check_prices,
    fair_prices,
    grade_of,
    is_out_of_group,
)
from app.engine.decision.price_import import read_prices, save_prices
from app.engine.decision.signal_register import record_check
from app.models.bookmaker import Bookmaker, TypedOdds
from app.models.enums import MarketCategory
from tests.test_bet_register import _prediction, client, match, site  # noqa: F401
from tests.test_price_import import REAL_FILE, REAL_NOW, do_import, line


def test_the_real_file(db_session):
    save_prices(db_session, read_prices(db_session, REAL_FILE, REAL_NOW), REAL_NOW)
    check = check_prices(db_session, REAL_NOW)
    # The double chance 1X of Arsenal – Ipswich is only on two sites, and so are six corner lines.
    assert (check.prices, check.skipped) == (751, 8)
    names = dict(db_session.execute(select(Bookmaker.id, Bookmaker.name)).tuples().all())

    palace = [s for s in check.signals if s.match.home_team.name == "Brentford"]
    [signal] = palace
    assert (signal.match.away_team.name, signal.market.category) == ("Crystal Palace", MarketCategory.MATCH_RESULT)
    assert (signal.outcome.code, names[signal.price.bookmaker_id], signal.price.decimal_odds) == ("AWAY", "bet365", 5.25)
    assert signal.grade == SignalGrade.OUT_OF_GROUP
    low, high = signal.advantage
    assert low == pytest.approx(0.0, abs=0.005) and high == pytest.approx(0.045, abs=0.005)

    # No price beats the others for sure, on any market.
    assert {s.grade for s in check.signals} == {SignalGrade.OUT_OF_GROUP}
    main = (MarketCategory.MATCH_RESULT, MarketCategory.DOUBLE_CHANCE)
    assert [s.outcome.code for s in check.signals if s.market.category in main] == ["AWAY", "DRAW_AWAY"]
    assert sum(s.market.category == MarketCategory.CORNERS_RESULT for s in check.signals) == 4
    # Two of the three others have no 1X there: the fair price can't be computed.
    ipswich = next(s for s in check.signals if s.market.category == MarketCategory.DOUBLE_CHANCE)
    assert ipswich.fair is None and ipswich.advantage is None
    assert sorted(names[i] for i in ipswich.incomplete) == ["Sisal", "ePlay24"]


def test_the_fair_price_is_the_average_of_the_others_without_margin():
    line_a, line_b = {"OVER": 1.80, "UNDER": 2.00}, {"OVER": 1.90, "UNDER": 1.90}
    fair = fair_prices([line_a, line_b], ("OVER", "UNDER"), 1.0)
    share_a = (1 / 1.80) / (1 / 1.80 + 1 / 2.00)
    assert fair["OVER"].proportional == pytest.approx((share_a + 0.5) / 2)
    assert fair["OVER"].power > fair["OVER"].proportional  # the power method takes more off the longshot
    for method in ("proportional", "power"):
        assert sum(getattr(p, method) for p in fair.values()) == pytest.approx(1.0)
    # One complete line is not an average.
    assert fair_prices([line_a, {"OVER": 1.90}], ("OVER", "UNDER"), 1.0) is None
    # Two outcomes in three win a double chance.
    codes = ("HOME_DRAW", "HOME_AWAY", "DRAW_AWAY")
    double = fair_prices([dict(zip(codes, (1.30, 1.25, 1.75), strict=True))] * 2, codes, 2.0)
    assert sum(p.proportional for p in double.values()) == pytest.approx(2.0)
    assert sum(p.power for p in double.values()) == pytest.approx(2.0)
    assert all(p.power < 1 for p in double.values())


def test_the_three_thresholds():
    assert grade_of((0.051, 0.09), 0.02) == SignalGrade.ERROR
    assert grade_of((0.05, 0.09), 0.20) == SignalGrade.INTERESTING  # "sopra" 5%
    assert grade_of((0.001, 0.09), 0.02) == SignalGrade.INTERESTING
    assert grade_of((0.0, 0.09), 0.02) is None
    assert grade_of((-0.01, 0.09), 0.08) == SignalGrade.OUT_OF_GROUP  # "almeno" 8%
    assert grade_of((-0.01, 0.09), 0.079) is None
    assert grade_of(None, 0.10) == SignalGrade.OUT_OF_GROUP
    assert is_out_of_group(2.16 / 2.00 - 1)  # 8% exactly, whatever the binary fraction says


def _over_under(name: str, over: str, under: str, **kwargs) -> list[str]:
    odds = (("OVER", over), ("UNDER", under))
    return [line(code, o, name=name, market="GOL_TOTALI", number="2.5", **kwargs) for code, o in odds]


GROUP = (*_over_under("Sisal", "1.90", "1.90"), *_over_under("ePlay24", "1.88", "1.92"))


def test_the_page(db_session, match, client):  # noqa: F811
    do_import(db_session, *GROUP, *_over_under("bet365", "2.25", "1.90"))
    data = client.get("/price-errors").json()
    assert (data["prices"], data["skipped"], data["min_bookmakers"]) == (6, 0, 3)
    [signal] = data["signals"]
    assert (signal["bookmaker"], signal["odds"], signal["outcome_label"]) == ("bet365", 2.25, "OVER")
    assert (signal["grade"], signal["out_of_group"]) == ("ERROR", True)  # it is both
    low, high = signal["advantage"]
    assert 0.05 < low <= high and signal["above_average"] == pytest.approx(2.25 / 1.89 - 1)
    assert signal["fair_odds"] == pytest.approx([2.25 / (1 + high), 2.25 / (1 + low)])
    assert [(o["bookmaker"], o["odds"], o["complete"]) for o in signal["others"]] == [
        ("Sisal", 1.9, True), ("ePlay24", 1.88, True),
    ]  # fmt: skip
    # Our model only comments: its probability is shown, never used.
    ours = _prediction(db_session, match, "OVER").probability
    assert signal["our_probability"] == pytest.approx(ours)


def test_with_three_sites_a_wrong_price_moves_the_others_too(db_session, match):  # noqa: F811
    # The Over at 2.25 comes with an Under at 1.60: to the average it says "the Under is
    # likely", so the ordinary Unders of the other two look generous. It follows from
    # leaving out only the price being judged.
    do_import(db_session, *GROUP, *_over_under("bet365", "2.25", "1.60"))
    signals = check_prices(db_session).signals
    assert [(s.outcome.code, s.price.decimal_odds) for s in signals] == [("OVER", 2.25), ("UNDER", 1.92), ("UNDER", 1.9)]
    assert signals[0].grade == SignalGrade.ERROR


def test_three_bookmakers_are_needed_and_only_the_active_ones_count(db_session, match, client):  # noqa: F811
    do_import(db_session, *GROUP[:2], *_over_under("bet365", "2.25", "1.90"))
    data = client.get("/price-errors").json()
    assert (data["signals"], data["prices"], data["skipped"]) == ([], 0, 4)

    do_import(db_session, *GROUP[2:])
    assert len(client.get("/price-errors").json()["signals"]) == 1
    db_session.get(Bookmaker, site(db_session, "Sisal")).active = False
    db_session.flush()
    assert client.get("/price-errors").json()["signals"] == []


def test_only_matches_not_started(db_session, match):  # noqa: F811
    do_import(db_session, *GROUP, *_over_under("bet365", "2.25", "1.90"))
    assert len(check_prices(db_session, match.kickoff_utc - timedelta(minutes=1)).signals) == 1
    assert check_prices(db_session, match.kickoff_utc).signals == []


def test_going_back_to_the_site(db_session, match, client):  # noqa: F811
    two_hours_ago = datetime.now(UTC) - timedelta(hours=2)
    do_import(db_session, *GROUP, *_over_under("bet365", "2.25", "1.90", read=two_hours_ago))
    [signal] = client.get("/price-errors").json()["signals"]
    payload = {k: signal[k] for k in ("market_outcome_id", "bookmaker_id")}

    # Still there: a new reading at the same price, and the old one stays in the history.
    answer = client.post("/price-errors/check", json={**payload, "still_there": True})
    assert answer.status_code == 200
    [again] = client.get("/price-errors").json()["signals"]
    assert again["odds"] == 2.25 and again["read_at"] == answer.json()["read_at"] > signal["read_at"]
    history = select(func.count()).select_from(TypedOdds).filter_by(**payload)
    assert db_session.scalar(history) == 2
    # It is not a price typed by hand, which would become a bet of the register.
    assert db_session.scalar(history.where(TypedOdds.import_id.is_(None))) == 0

    # Gone: it no longer counts, not even among the others.
    assert client.post("/price-errors/check", json={**payload, "still_there": False}).status_code == 200
    data = client.get("/price-errors").json()
    assert (data["signals"], data["prices"]) == ([], 3)  # the three of the Under
    refused = client.post("/price-errors/check", json={**payload, "still_there": True})
    assert refused.status_code == 409 and "ricarica la pagina" in refused.json()["detail"]


def test_a_started_match_is_not_checked(db_session, match):  # noqa: F811
    do_import(db_session, *GROUP, *_over_under("bet365", "2.25", "1.90"))
    [signal] = check_prices(db_session).signals
    with pytest.raises(OddsNotAccepted, match="già iniziata"):
        record_check(db_session, signal.outcome.id, signal.price.bookmaker_id, True, match.kickoff_utc)
