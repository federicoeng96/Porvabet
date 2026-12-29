"""Updates from football-data.co.uk: xG, upcoming matches with odds, freshness.
Synthetic teams and prices, real column layout."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.deps import get_db
from app.ingestion.updates import data_status, update_fixtures, update_results
from app.main import app
from app.models.core import DataUpdate
from app.models.enums import MatchStatus
from app.models.market import Market, MarketOutcome, OddsQuote
from app.models.match import Match
from app.models.stats import TeamMatchStats
from app.providers.football_data_co_uk.provider import FootballDataCoUkProvider, season_label_for

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 8, 20, 9, 0, tzinfo=UTC)
HEADER = "Div,Date,Time,HomeTeam,AwayTeam,B365H,B365D,B365A,AvgH,AvgD,AvgA,Avg>2.5,Avg<2.5"
FIXTURES_CSV = f"""\ufeff{HEADER}
E0,22/08/2026,15:00,Synthetic United,Synthetic City,2.10,3.40,3.60,2.05,3.45,3.70,1.80,2.05
I1,22/08/2026,19:45,Sintetica,Prova,1.50,4.20,6.50,1.52,4.10,6.40,,
D1,22/08/2026,14:30,Muster,Beispiel,2.00,3.50,3.50,2.00,3.50,3.50,1.90,1.90
E0,15/08/2026,15:00,Synthetic Town,Synthetic Rovers,2.00,3.50,3.50,2.00,3.50,3.50,1.90,1.90
"""


def _provider(responses: dict[str, str | int]) -> FootballDataCoUkProvider:
    def handler(request: httpx.Request) -> httpx.Response:
        answer = responses.get(request.url.path, 503)
        if isinstance(answer, int):
            return httpx.Response(answer)
        return httpx.Response(200, content=answer.encode("utf-8"))

    return FootballDataCoUkProvider(http_client=httpx.Client(transport=httpx.MockTransport(handler)))


def _future_fixtures(days: int = 3) -> str:
    day = (date.today() + timedelta(days=days)).strftime("%d/%m/%Y")
    return f"{HEADER}\nE0,{day},15:00,Synthetic United,Synthetic City,2.10,3.40,3.60,2.05,3.45,3.70,1.80,2.05\n"


def _results(home_goals: int = 2) -> tuple[str, str]:
    """(path, content) of the current season file, one match played a week ago."""
    day = date.today() - timedelta(days=7)
    code = season_label_for(date.today())
    path = f"/mmz4281/{code[2:4]}{code[-2:]}/E0.csv"
    return path, (
        "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,HxG,AxG,AvgH,AvgD,AvgA\n"
        f"E0,{day:%d/%m/%Y},15:00,Synthetic Town,Synthetic Rovers,{home_goals},1,1.84,0.77,2.00,3.50,3.50\n"
    )


def _quotes(db, match) -> dict[tuple[str, str], OddsQuote]:
    rows = db.execute(
        select(MarketOutcome.code, OddsQuote)
        .join(Market, Market.id == MarketOutcome.market_id)
        .join(OddsQuote, OddsQuote.market_outcome_id == MarketOutcome.id)
        .where(Market.match_id == match.id)
    )
    return {(q.bookmaker, code): q for code, q in rows}


def test_fixtures_file_gives_upcoming_matches_of_our_leagues_with_odds():
    epl, serie_a = FootballDataCoUkProvider().parse_fixtures_csv(FIXTURES_CSV.lstrip("\ufeff"), NOW)

    assert (epl.competition_code, epl.season_label, epl.home_team_name) == ("EPL", "2026/2027", "Synthetic United")
    assert epl.kickoff_utc == datetime(2026, 8, 22, 14, 0, tzinfo=UTC)  # 15:00 in London, summer time
    assert epl.odds_1x2["Bet365"] == {"H": 2.10, "D": 3.40, "A": 3.60}
    assert epl.odds_over_under_2_5["Market Average"] == {"OVER": 1.80, "UNDER": 2.05}
    assert epl.odds_captured_at == NOW
    assert serie_a.competition_code == "SERIE_A"
    assert serie_a.odds_over_under_2_5 == {}  # not published: absent, not invented


def test_a_page_that_is_not_the_fixtures_file_is_an_error_not_an_empty_list():
    with pytest.raises(ValueError, match="missing columns"):
        FootballDataCoUkProvider().parse_fixtures_csv("<html>\nmanutenzione\n", NOW)


def test_season_label_for():
    assert season_label_for(date(2026, 7, 1)) == "2026/2027"
    assert season_label_for(date(2027, 6, 30)) == "2026/2027"


def test_xg_is_stored_for_both_teams_and_optional(db_session):
    path, content = _results()
    assert update_results(db_session, _provider({path: content}), "EPL", season_label_for(date.today()))

    home, away = db_session.scalars(select(TeamMatchStats).order_by(TeamMatchStats.is_home.desc())).all()
    assert (home.xg, home.xga) == (1.84, 0.77)
    assert (away.xg, away.xga) == (0.77, 1.84)

    without = content.replace(",HxG,AxG", "").replace(",1.84,0.77", "")
    record = FootballDataCoUkProvider().parse_csv(without, "EPL", "2025/2026")[0]
    assert record.home_xg is None and record.away_xg is None


def test_new_odds_replace_the_old_ones_until_the_match_is_played(db_session):
    first = _future_fixtures()
    assert update_fixtures(db_session, _provider({"/fixtures.csv": first}))
    match = db_session.scalar(select(Match))
    before = _quotes(db_session, match)["Bet365", "HOME"].captured_at

    assert update_fixtures(db_session, _provider({"/fixtures.csv": first.replace("2.10", "2.25")}))

    db_session.expire_all()
    assert db_session.scalars(select(Match)).all() == [match]
    quote = _quotes(db_session, match)["Bet365", "HOME"]
    assert quote.decimal_odds == 2.25
    assert quote.captured_at > before


def test_one_file_failing_does_not_stop_the_others_and_is_remembered(db_session):
    provider = _provider({"/fixtures.csv": _future_fixtures()})
    messages: list[str] = []

    assert not update_results(db_session, provider, "EPL", season_label_for(date.today()), messages.append)
    assert update_fixtures(db_session, provider, messages.append)

    assert "il sito ha risposto con un errore (503)" in messages[0]
    rows = {u.dataset: u for u in db_session.scalars(select(DataUpdate))}
    assert rows["results:EPL"].last_success_at is None
    assert rows["results:EPL"].last_error
    assert rows["fixtures"].last_success_at is not None
    assert rows["fixtures"].last_error is None


def test_status_warns_when_data_was_never_downloaded_or_is_old(db_session):
    now = datetime.now(UTC)
    assert len(data_status(db_session, now).warnings) == 2  # results, odds: never

    path, content = _results()
    serie_a_path = path.replace("E0", "I1")
    provider = _provider({path: content, serie_a_path: content, "/fixtures.csv": _future_fixtures(days=6)})
    season = season_label_for(date.today())
    assert update_results(db_session, provider, "EPL", season)
    assert data_status(db_session).results_updated_at is None  # Serie A still missing
    assert update_results(db_session, provider, "SERIE_A", season)
    assert update_fixtures(db_session, provider)

    fresh = data_status(db_session)
    assert fresh.warnings == []
    assert fresh.results_updated_at and fresh.odds_updated_at
    assert (fresh.upcoming_matches, fresh.upcoming_with_odds) == (1, 1)

    tomorrow = data_status(db_session, now + timedelta(hours=30))
    assert [w.split(":")[0] for w in tomorrow.warnings] == ["Quote delle prossime partite"]
    assert "30 ore fa" in tomorrow.warnings[0] or "29 ore fa" in tomorrow.warnings[0]
    assert len(data_status(db_session, now + timedelta(days=5)).warnings) == 2

    # The next attempt fails: data is still recent, but the user is told.
    assert not update_fixtures(db_session, _provider({}))
    assert "non è riuscito" in data_status(db_session).warnings[0]


def test_status_reports_played_matches_still_without_a_result(db_session):
    update_fixtures(db_session, _provider({"/fixtures.csv": _future_fixtures()}))
    match = db_session.scalar(select(Match))
    assert match.status == MatchStatus.SCHEDULED
    warnings = data_status(db_session, match.kickoff_utc + timedelta(days=4)).warnings
    assert any(w.startswith("Partite già passate ma senza risultato: 1.") for w in warnings)


def test_data_status_endpoint(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        body = TestClient(app, base_url="http://127.0.0.1:8000").get("/data-status").json()
    finally:
        app.dependency_overrides.clear()
    assert body["results_updated_at"] is None
    assert body["warnings"]


def test_windows_scripts_survive_powershell_5_and_a_double_click():
    """Windows PowerShell 5.1 misreads accents in files without a BOM, and turns
    redirected warnings of git/pip/npm into errors that stop the script."""
    start = (ROOT / "start.ps1").read_bytes()
    assert start.isascii() and (ROOT / "setup.ps1").read_bytes().isascii()
    code = [line for line in start.decode().splitlines() if not line.lstrip().startswith("#")]
    assert not any("2>" in line for line in code)

    launcher = (ROOT / "Porvabet.cmd").read_bytes()
    assert launcher.isascii()
    assert launcher.count(b"\n") == launcher.count(b"\r\n")
    assert b'-ExecutionPolicy Bypass -File "%~dp0start.ps1"' in launcher
