"""The import of prices from a text: what is recognized, what is refused and why, and what
the rest of the site does with them."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.engine.decision.analysis_runner import run_analysis_for_match
from app.engine.decision.bet_register import register
from app.engine.decision.price_import import (
    COLUMNS,
    TIME_ZONE,
    TextNotReadable,
    read_prices,
    save_prices,
)
from app.engine.decision.typed_prices import last_odds
from app.ingestion.match_ingestion import ingest_upcoming_fixture
from app.ingestion.team_names import TeamNames
from app.models.bookmaker import Bookmaker, PriceImport, TypedOdds
from app.models.market import Market, MarketOutcome
from app.models.match import Match
from app.providers.base.dto import UpcomingFixtureRecord
from tests.test_bet_register import KICKOFF, SEASON, _prediction, client, match, site, type_odds  # noqa: F401
from tests.test_matches_api import _NoOpOddsProvider, _seed_matches_with_count_stats

REAL_FILE = (Path(__file__).parent / "fixtures" / "quote-premier-30-12-2026.csv").read_text()
REAL_NOW = datetime(2026, 12, 30, 16, 0, tzinfo=TIME_ZONE)
HEADER = ";".join(COLUMNS)


def _italian(when: datetime) -> str:
    return when.astimezone(TIME_ZONE).strftime("%d/%m/%Y %H:%M")


def line(
    outcome="1", odds="2.10", name="Sisal", market="1X2", number="", home="Synth A", away="Synth B",
    read=None, kickoff=KICKOFF, league="Premier League",
) -> str:  # fmt: skip
    day, hour = _italian(kickoff).split()
    read = _italian(read or datetime.now(UTC) - timedelta(hours=1))
    return f"{day};{hour};{league};{home};{away};{market};{number};{outcome};{name};{odds};{read}"


def text(*lines: str) -> str:
    return "\n".join((HEADER, *lines))


def do_import(db, *lines: str) -> PriceImport:
    return save_prices(db, read_prices(db, text(*lines)))


def in_force(db, outcome_id: int) -> dict[int, float]:
    return {p.bookmaker_id: p.decimal_odds for p in last_odds(db, [outcome_id]).get(outcome_id, [])}


def test_every_line_of_the_real_file_is_recognized(db_session):
    read = read_prices(db_session, REAL_FILE, REAL_NOW)
    assert (len(read.rows), read.rejected) == (759, [])
    assert Counter(row.bookmaker.name for row in read.rows) == {
        "Betsson": 197, "Sisal": 196, "ePlay24": 196, "bet365": 170,
    }  # fmt: skip
    assert len(read.matches) == 17 and all(m.is_new for m in read.matches)
    assert Counter(row.market.category.value for row in read.rows) == {
        "MATCH_RESULT": 204, "DOUBLE_CHANCE": 202, "TOTAL_GOALS": 136, "BOTH_TEAMS_TO_SCORE": 136,
        "CORNERS_RESULT": 45, "CORNERS": 36,
    }  # fmt: skip

    record = save_prices(db_session, read, REAL_NOW)
    assert (record.saved, record.new_matches) == (759, 17)
    # The same file again: nothing twice.
    again = read_prices(db_session, REAL_FILE, REAL_NOW)
    assert (len(again.rows), again.to_save) == (759, [])
    assert not any(m.is_new for m in again.matches)

    newcastle = db_session.scalar(select(Match).where(Match.external_ref.contains("newcastle_nott_m_forest")))
    assert (newcastle.home_team.name, newcastle.away_team.name) == ("Newcastle", "Nott'm Forest")
    assert newcastle.kickoff_utc == datetime(2026, 12, 30, 19, 30, tzinfo=UTC)
    labels = set(db_session.scalars(select(Market.label).where(Market.match_id == newcastle.id)))
    assert {"1X2", "Doppia chance", "Over/Under 2.5 gol", "Goal/No goal", "1X2 corner"} <= labels


def test_different_names_of_the_same_club():
    names = TeamNames(["Nott'm Forest", "Man United", "Synth A"])
    for spelling, expected in {
        "Nottingham": "Nott'm Forest",
        "NOTTINGHAM FOREST": "Nott'm Forest",
        "Nott'm Forest": "Nott'm Forest",
        "Manchester United": "Man United",
        "Man Utd": "Man United",
        "Manchester City FC": "Man City",  # known even when it is not in the database
        "AC Milan": "Milan",
        "FC Internazionale Milano": "Inter",
        "Leeds Utd": "Leeds",
        "synth a": "Synth A",
    }.items():
        assert names.find(spelling) == expected, spelling
    # Never a guess, only a suggestion.
    assert names.find("Nottingam") is None and names.closest("Nottingam") == "Nott'm Forest"
    assert names.find("Manchester") is None


def test_the_reason_of_every_line_left_out(db_session, match):  # noqa: F811
    future = datetime.now(UTC) + timedelta(hours=2)
    lines = {
        line(): None,
        line(odds="2,20", outcome="X"): None,  # a comma is as good as a dot
        line(outcome="over", number="2,5", market="gol totali"): None,
        line(name="Snai"): "bookmaker non in elenco: Snai",
        line(home="Nottingam"): "squadra non riconosciuta: Nottingam (forse Nott'm Forest?)",
        line(league="Liga"): "campionato non gestito: Liga (solo Premier League e Serie A)",
        line(market="1X2_PRIMO_TEMPO"): "mercato non riconosciuto: 1X2_PRIMO_TEMPO",
        line(outcome="3"): "esito non valido per 1X2: 3",
        line(number="1.5"): "1X2 non ha una linea, ma c'è scritto 1.5",
        line(market="CORNER_TOTALI", number="9", outcome="OVER"): "linea non valida: 9 (deve finire con ,5)",
        line(odds="1.00"): "quota non valida: 1.00",
        line(odds="-2"): "quota non valida: -2",
        line(odds=""): "quota non valida: manca",
        line(read=future): "ora di lettura nel futuro",
        line(home="Synth B", away="Synth A"): "casa e ospite invertite: in Porvabet è Synth A – Synth B",
        line(home="Synth B", away="Synth B"): "casa e ospite sono la stessa squadra",
        line().rsplit(";", 1)[0]: "non ha 11 colonne",
    }  # fmt: skip
    read = read_prices(db_session, text(*lines))
    assert len(read.rows) == 3
    assert {r.text: r.reason for r in read.rejected} == {t: reason for t, reason in lines.items() if reason}
    assert [r.line for r in read.rejected][:2] == [5, 6]  # as in the text, titles included
    assert read.unknown_bookmakers == ["Snai"]


def test_prices_read_after_kickoff_are_refused(db_session, match):  # noqa: F811
    match.kickoff_utc = datetime.now(UTC) - timedelta(hours=1)
    db_session.flush()
    late = line(read=datetime.now(UTC) - timedelta(minutes=30))
    before = line(read=datetime.now(UTC) - timedelta(hours=2))
    read = read_prices(db_session, text(late, before))
    assert [r.reason for r in read.rejected] == ["letta a partita iniziata"]
    assert len(read.rows) == 1  # it was read in time, even if it is imported now

    unknown = line(home="Synth C", away="Synth D", kickoff=datetime.now(UTC) - timedelta(hours=1))
    assert "già iniziata" in read_prices(db_session, text(unknown)).rejected[0].reason


def test_the_text_as_a_whole(db_session, match):  # noqa: F811
    for bad, reason in {
        "": "nessuna riga",
        HEADER: "solo la riga dei titoli",
        HEADER.replace(";letta_il", "") + "\n" + line(): "mancano queste colonne: letta_il",
        "ciao a tutti": "Formato non riconosciuto",
    }.items():
        with pytest.raises(TextNotReadable, match=reason):
            read_prices(db_session, bad)
    # Pasted without titles, or from a spreadsheet, or saved by Windows.
    assert len(read_prices(db_session, line()).rows) == 1
    assert len(read_prices(db_session, text(line()).replace(";", "\t")).rows) == 1
    assert len(read_prices(db_session, "\ufeff" + text(line(), "", line("2")).replace("\n", "\r\n")).rows) == 2
    # The columns in another order.
    values = dict(zip(COLUMNS, line().split(";"), strict=True))
    swapped = f"{';'.join(reversed(COLUMNS))}\n{';'.join(values[c] for c in reversed(COLUMNS))}"
    assert len(read_prices(db_session, swapped).rows) == 1


def test_the_price_read_last_counts_and_the_others_are_kept(db_session, match):  # noqa: F811
    home = _prediction(db_session, match, "HOME").market_outcome_id
    sisal, now = site(db_session, "Sisal"), datetime.now(UTC)
    do_import(db_session, line(odds="2.10", read=now - timedelta(hours=1)))
    # An older reading that arrives later is only history.
    do_import(db_session, line(odds="2.50", read=now - timedelta(hours=3)))
    assert in_force(db_session, home) == {sisal: 2.1}
    # Twice in one text: again the last one read, whatever the order of the lines.
    do_import(
        db_session,
        line(odds="2.30", read=now - timedelta(minutes=10)),
        line(odds="2.20", read=now - timedelta(minutes=30)),
    )
    assert in_force(db_session, home) == {sisal: 2.3}
    assert db_session.scalar(select(func.count()).select_from(TypedOdds)) == 4

    # One typed in by hand now is more recent.
    type_odds(db_session, home, 2.4, "Sisal")
    assert in_force(db_session, home) == {sisal: 2.4}


def test_imported_prices_are_not_bets(db_session, match):  # noqa: F811
    prediction = _prediction(db_session, match, "HOME")
    do_import(db_session, line(odds="2.60"), line(odds="2.20", name="bet365"))
    assert register(db_session) == []
    saved = db_session.scalars(select(TypedOdds)).first()
    assert saved.final_probability == prediction.probability
    type_odds(db_session, prediction.market_outcome_id, 2.1, "Sisal")
    (row,) = register(db_session)
    assert (row.bookmaker, row.odds) == ("Sisal", 2.1)


def test_a_new_match_gets_its_analysis_from_the_import(db_session, match, client):  # noqa: F811
    """From the text to the table of the site, in one go."""
    prices = [
        line(outcome, odds, name, home="Synth C", away="Synth D")
        for name, all_odds in {"Sisal": ("2.10", "3.40", "3.50"), "bet365": ("2.05", "3.50", "3.70")}.items()
        for outcome, odds in zip("1X2", all_odds, strict=True)
    ]
    payload = {"text": text(*prices, line(name="Snai"))}
    preview = client.post("/price-import/preview", json=payload).json()
    assert (preview["recognized"], preview["to_save"], len(preview["rejected"])) == (6, 6, 1)
    assert [(m["home_team"], m["is_new"], m["prices"], m["bookmakers"]) for m in preview["matches"]] == [
        ("Synth C", True, 6, 2)
    ]
    assert db_session.scalar(select(func.count()).select_from(TypedOdds)) == 0  # only a preview

    saved = client.post("/price-import", json=payload).json()
    assert (saved["analyzed"], saved["not_analyzed"]) == (1, [])
    assert [p["saved"] for p in client.get("/price-import").json()] == [6]
    created = db_session.scalar(select(Match).where(Match.external_ref.startswith("import:")))
    detail = client.get(f"/matches/{created.id}").json()
    (away,) = [
        o for m in detail["markets"] if m["label"] == "1X2" for o in m["outcomes"] if o["outcome_label"] == "AWAY"
    ]
    assert {p["odds"] for p in away["prices"]} == {3.5, 3.7}
    # The level comes from the best price, and the prices now know our probability.
    assert (away["bookmaker_odds"], away["bookmaker_name"]) == (3.7, "bet365")
    assert all(p.final_probability is not None for p in db_session.scalars(select(TypedOdds)))

    assert client.post("/price-import", json=payload).status_code == 409  # nothing new
    assert client.post("/price-import/preview", json={"text": "boh"}).status_code == 422


def test_the_new_match_becomes_the_one_of_the_data_source(db_session, match):  # noqa: F811
    do_import(db_session, line(home="Synth C", away="Synth D"))
    fixture = UpcomingFixtureRecord("EPL", SEASON, KICKOFF, "Synth C", "Synth D", "football_data_org:1")
    updated = ingest_upcoming_fixture(db_session, fixture)
    assert updated.external_ref.startswith("import:")
    assert db_session.scalar(select(func.count()).select_from(TypedOdds)) == 1


def test_the_kickoff_of_porvabet_wins(db_session, match, client):  # noqa: F811
    moved = line(kickoff=KICKOFF + timedelta(hours=1))
    (row,) = client.post("/price-import/preview", json={"text": text(moved)}).json()["matches"]
    assert not row["is_new"] and row["kickoff_utc"] != row["kickoff_in_text"]
    do_import(db_session, moved)
    assert match.kickoff_utc == KICKOFF


def test_markets_with_and_without_our_probability(db_session):
    _seed_matches_with_count_stats(db_session, n_rounds=26)
    fixture = UpcomingFixtureRecord("EPL", SEASON, KICKOFF, "Count A", "Count B", "count:next")
    count_match = ingest_upcoming_fixture(db_session, fixture)
    teams = {"home": "Count A", "away": "Count B"}
    do_import(
        db_session,
        line("UNDER", "1.12", market="CORNER_CASA", number="6.5", **teams),
        line("OVER", "1.25", market="TIRI_IN_PORTA_OSPITE", number="3.5", **teams),
        line("1", "1.36", market="CORNER_1X2", **teams),
    )
    run_analysis_for_match(db_session, count_match.id, odds_provider=_NoOpOddsProvider())
    found = db_session.execute(
        select(Market.label, MarketOutcome.code, TypedOdds.final_probability)
        .join(MarketOutcome, MarketOutcome.market_id == Market.id)
        .join(TypedOdds, TypedOdds.market_outcome_id == MarketOutcome.id)
    )
    assert {(label, code): p is not None for label, code, p in found} == {
        ("Corner Count A Over/Under 6.5", "UNDER"): True,
        ("Tiri in porta Count B Over/Under 3.5", "OVER"): True,
        ("1X2 corner", "HOME"): False,  # the engine doesn't price it
    }


def test_a_site_turned_off_is_kept_but_not_used(db_session, match, client):  # noqa: F811
    home = _prediction(db_session, match, "HOME").market_outcome_id
    db_session.scalar(select(Bookmaker).where(Bookmaker.name == "Sisal")).active = False
    payload = {"text": text(line())}
    assert [b["active"] for b in client.post("/price-import/preview", json=payload).json()["bookmakers"]] == [False]
    client.post("/price-import", json=payload)
    assert in_force(db_session, home) == {}
    db_session.scalar(select(Bookmaker).where(Bookmaker.name == "Sisal")).active = True
    db_session.flush()
    assert list(in_force(db_session, home).values()) == [2.1]


def test_the_match_page_shows_the_prices_we_have_no_probability_for(db_session, match, client):  # noqa: F811
    do_import(
        db_session,
        line("1", "1.36", market="CORNER_1X2"),
        line("1", "1.25", name="ePlay24", market="CORNER_1X2"),
        line("X", "7.50", market="CORNER_1X2"),
        line("OVER", "9.00", market="GOL_TOTALI", number="6.5"),
        line("OVER", "1.90", market="GOL_TOTALI", number="2.5"),
    )
    detail = client.get(f"/matches/{match.id}").json()
    others = {
        (m["label"], o["outcome_label"]): sorted(p["odds"] for p in o["prices"])
        for m in detail["other_markets"]
        for o in m["outcomes"]
    }
    assert others == {
        ("1X2 corner", "HOME"): [1.25, 1.36],
        ("1X2 corner", "DRAW"): [7.5],
        ("Over/Under 6.5 gol", "OVER"): [9.0],  # a line the engine doesn't price
    }
    assert "1X2 corner" not in {m["label"] for m in detail["markets"]}

    # Without an analysis every price is among these.
    do_import(db_session, line(home="Synth C", away="Synth D"))
    created = db_session.scalar(select(Match).where(Match.external_ref.startswith("import:")))
    detail = client.get(f"/matches/{created.id}").json()
    assert detail["markets"] == [] and [m["label"] for m in detail["other_markets"]] == ["1X2"]
