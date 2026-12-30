"""The register of the prices out of line: recorded by themselves, with result and CLV."""

from datetime import UTC, datetime, timedelta
from statistics import mean

import pytest
from sqlalchemy import select

from app.engine.decision.bet_register import register
from app.engine.decision.price_errors import SignalGrade, check_prices, fair_prices
from app.engine.decision.price_import import read_prices, save_prices
from app.engine.decision.signal_register import (
    SignalStatus,
    once_each,
    record_check,
    record_signals,
    signal_register,
)
from app.models.bookmaker import Bookmaker
from app.models.enums import MarketCategory
from app.models.market import Market, MarketOutcome
from tests.test_bet_register import KICKOFF, _play, client, match, site, type_odds  # noqa: F401
from tests.test_price_errors import GROUP, _over_under
from tests.test_price_import import REAL_FILE, REAL_NOW, do_import, line, text

AFTER = KICKOFF + timedelta(hours=3)
EARLY = datetime.now(UTC) - timedelta(hours=3)
LATE = datetime.now(UTC) - timedelta(minutes=10)


def _group(read: datetime) -> list[str]:
    return [*_over_under("Sisal", "1.90", "1.90", read=read), *_over_under("ePlay24", "1.88", "1.92", read=read)]


FIRST = [*_group(EARLY), *_over_under("bet365", "2.25", "1.90", read=EARLY)]


def _import_and_record(db, *lines: str, now: datetime | None = None) -> int:
    do_import(db, *lines)
    return record_signals(db, check_prices(db).signals, now)


def test_every_signal_of_an_import_is_recorded_once(db_session, match, client):  # noqa: F811
    answer = client.post("/price-import", json={"text": text(*FIRST)})
    assert answer.status_code == 200 and answer.json()["signals"] == {
        "ERROR": 1, "INTERESTING": 0, "OUT_OF_GROUP": 0,
    }  # fmt: skip
    data = client.get("/register/signals").json()
    [row] = data["rows"]
    assert (row["bookmaker"], row["odds"], row["outcome_label"], row["grade"]) == ("bet365", 2.25, "OVER", "ERROR")
    assert (row["status"], row["won"], row["clv"], row["started"]) == (None, None, None, False)
    assert row["advantage"][0] > 0.05 and row["our_probability"] is not None
    assert (data["grades"]["ERROR"]["count"], data["everything"]["count"], data["gone"]["count"]) == (1, 1, 0)
    assert client.get("/price-errors").json()["signals"][0]["in_register"] is True

    # Still there at the next import: it is the same bet, at the price it was first seen at.
    later = [*_group(LATE), *_over_under("bet365", "2.20", "1.90", read=LATE)]
    assert client.post("/price-import", json={"text": text(*later)}).status_code == 200
    assert [r["odds"] for r in client.get("/register/signals").json()["rows"]] == [2.25]
    # And it is not among the single bets, which are the prices typed by hand.
    assert register(db_session) == []


def test_result_and_clv_from_the_last_import_before_kickoff(db_session, match):  # noqa: F811
    _import_and_record(db_session, *FIRST)
    # Two sites are read again later. bet365 as well, but its own price is not a judge of itself.
    middle = datetime.now(UTC) - timedelta(hours=1)
    do_import(db_session, *_over_under("Sisal", "2.50", "1.50", read=middle))
    closing = [("Sisal", "2.05", "1.75"), ("ePlay24", "2.00", "1.80")]
    lines = [text_line for name, over, under in closing for text_line in _over_under(name, over, under, read=LATE)]
    do_import(db_session, *lines, *_over_under("bet365", "1.20", "4.00", read=LATE))

    [before] = signal_register(db_session)
    assert (before.started, before.clv, before.closing_at) == (False, None, None)  # not the last one yet
    [row] = signal_register(db_session, AFTER)
    fair = fair_prices([{"OVER": 2.05, "UNDER": 1.75}, {"OVER": 2.00, "UNDER": 1.80}], ("OVER", "UNDER"), 1.0)["OVER"]
    assert row.clv == pytest.approx(2.25 * mean((fair.proportional, fair.power)) - 1)
    assert row.closing_at == LATE.replace(second=0, microsecond=0) and row.won is None

    _play(db_session, 2, 1)
    [row] = signal_register(db_session, AFTER)
    assert row.won is True


def test_no_clv_against_the_prices_the_signal_came_from(db_session, match):  # noqa: F811
    _import_and_record(db_session, *FIRST)
    [row] = signal_register(db_session, AFTER)
    assert row.clv is None
    do_import(db_session, *_over_under("Sisal", "1.95", "1.85", read=LATE))  # one site is not an average
    [row] = signal_register(db_session, AFTER)
    assert row.clv is None


def test_confirmed_and_gone(db_session, match, client):  # noqa: F811
    client.post("/price-import", json={"text": text(*FIRST)})
    [signal] = client.get("/price-errors").json()["signals"]
    payload = {k: signal[k] for k in ("market_outcome_id", "bookmaker_id")}

    client.post("/price-errors/check", json={**payload, "still_there": True})
    data = client.get("/register/signals").json()
    assert [r["status"] for r in data["rows"]] == ["CONFIRMED"] and data["confirmed"]["count"] == 1
    # Seen on the site and gone later: it could be played.
    client.post("/price-errors/check", json={**payload, "still_there": False})
    data = client.get("/register/signals").json()
    assert (data["confirmed"]["count"], data["gone"]["count"], data["everything"]["count"]) == (1, 0, 1)


def test_the_ones_that_were_gone_are_counted_apart(db_session, match, client):  # noqa: F811
    client.post("/price-import", json={"text": text(*FIRST)})
    [signal] = client.get("/price-errors").json()["signals"]
    payload = {k: signal[k] for k in ("market_outcome_id", "bookmaker_id")}
    client.post("/price-errors/check", json={**payload, "still_there": False})
    data = client.get("/register/signals").json()
    assert (data["gone"]["count"], data["everything"]["count"], data["grades"]["ERROR"]["count"]) == (1, 0, 0)

    # If a later import finds it again, it is a new one.
    now = datetime.now(UTC) + timedelta(minutes=5)
    fresh = _over_under("bet365", "2.25", "1.90", read=now)
    save_prices(db_session, read_prices(db_session, text(*fresh), now), now)
    assert record_signals(db_session, check_prices(db_session, now).signals, now) == 1
    assert [r.status for r in signal_register(db_session)] == [SignalStatus.GONE, None]


def test_a_price_typed_by_hand_waits_for_the_confirmation(db_session, match, client):  # noqa: F811
    do_import(db_session, *GROUP, line("UNDER", "1.90", name="bet365", market="GOL_TOTALI", number="2.5"))
    over = check_prices(db_session)
    assert over.signals == []
    outcome_id = _outcome(db_session, "OVER")
    type_odds(db_session, outcome_id, 2.25, "bet365")
    [signal] = client.get("/price-errors").json()["signals"]
    assert signal["in_register"] is False and client.get("/register/signals").json()["rows"] == []

    record_check(db_session, outcome_id, site(db_session, "bet365"), still_there=True)
    [row] = signal_register(db_session)
    assert (row.status, row.odds, row.grade) == (SignalStatus.CONFIRMED, 2.25, SignalGrade.ERROR)
    assert client.get("/price-errors").json()["signals"][0]["in_register"] is True


def test_two_grades_are_one_bet_in_the_total(db_session, match):  # noqa: F811
    _import_and_record(db_session, *FIRST, now=EARLY)
    # The others come closer: from possible error to interesting.
    others = [*_over_under("Sisal", "2.06", "1.75", read=LATE), *_over_under("ePlay24", "2.05", "1.76", read=LATE)]
    assert _import_and_record(db_session, *others, *_over_under("bet365", "2.25", "1.60", read=LATE)) == 1
    rows = signal_register(db_session)
    assert [r.grade for r in rows] == [SignalGrade.ERROR, SignalGrade.INTERESTING]
    assert [r.grade for r in once_each(rows)] == [SignalGrade.ERROR]


def test_the_real_file_goes_into_the_register(db_session):
    save_prices(db_session, read_prices(db_session, REAL_FILE, REAL_NOW), REAL_NOW)
    signals = check_prices(db_session, REAL_NOW).signals
    assert record_signals(db_session, signals, REAL_NOW) == 6
    assert record_signals(db_session, signals, REAL_NOW) == 0
    rows = signal_register(db_session, REAL_NOW)
    palace = next(r for r in rows if r.home_team == "Brentford")
    assert (palace.bookmaker, palace.odds, palace.grade) == ("bet365", 5.25, SignalGrade.OUT_OF_GROUP)
    assert palace.advantage[0] == pytest.approx(-0.0014, abs=0.0005)
    ipswich = next(r for r in rows if r.away_team == "Ipswich")
    assert (ipswich.probability, ipswich.advantage) == (None, None)


def test_turning_a_site_off_does_not_rewrite_the_register(db_session, match):  # noqa: F811
    _import_and_record(db_session, *FIRST)
    do_import(db_session, *_group(LATE))
    db_session.get(Bookmaker, site(db_session, "Sisal")).active = False
    db_session.flush()
    [row] = signal_register(db_session, AFTER)
    assert row.clv is not None


def _outcome(db, code: str) -> int:
    return db.scalar(
        select(MarketOutcome.id)
        .join(Market, Market.id == MarketOutcome.market_id)
        .where(Market.category == MarketCategory.TOTAL_GOALS, Market.line == 2.5, MarketOutcome.code == code)
        .order_by(MarketOutcome.id.desc())
    )
