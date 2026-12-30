"""BSD player data: reading within the limits, downloading with resume, report.

The answers are made up, in the shape described at https://sports.bzzoiro.com/docs/ (30/12/2026):
the real site has never been called from these tests.
"""

import re
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select, update

from app.bsd.client import RESERVE, BsdClient, BsdStop, BsdUnavailable, DailyLimit, clean_key
from app.bsd.download import SAMPLE, Download, season_label
from app.bsd.report import build_report
from app.models.bsd import BsdAnswer, BsdEvent
from app.models.core import Competition, Season, Team
from app.models.enums import MatchStatus
from app.models.match import Match
from app.models.stats import TeamMatchStats

KEY = "chiave-segreta-123"
NOW = datetime(2026, 12, 30, 12, tzinfo=UTC)
BACKEND = Path(__file__).resolve().parents[1]
TEAMS = 6


class FakeBsd:
    """Two leagues with one season each, 30 matches, every team twice against each other."""

    def __init__(self):
        self.asked: list[str] = []
        self.left = 7_500
        self.without_players = False
        self.broken: set[str] = set()
        self.leagues = {4: "Serie A", 1: "Premier League"}
        self.first_day = datetime(2026, 8, 22, 18, 45, tzinfo=UTC)

    def client(self) -> BsdClient:
        return BsdClient(KEY, httpx.MockTransport(self._answer), sleep=lambda _: None)

    def details(self) -> list[str]:
        return [path for path in self.asked if re.search(r"/events/\d+/", path)]

    def events(self, league: int) -> list[dict]:
        pairs = [(h, a) for h in range(TEAMS) for a in range(TEAMS) if h != a]
        return [
            {
                "id": league * 1000 + number,
                "event_date": (self.first_day + timedelta(days=3 * number)).isoformat(),
                "status": "finished",
                "home_team_id": league * 100 + home,
                "home_team": f"Club {home} di BSD",
                "away_team_id": league * 100 + away,
                "away_team": f"Club {away} di BSD",
                "home_score": 2,
                "away_score": 1,
                "replaced_by": None,
            }
            for number, (home, away) in enumerate(pairs)
        ]

    def _answer(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/api/v2")
        self.asked.append(path)
        assert request.headers["Authorization"] == f"Token {KEY}"
        assert KEY not in str(request.url)
        if self.left == 0:
            return httpx.Response(
                429, json={"code": "taster_exhausted"}, headers={"Retry-After": "9"}
            )
        self.left -= 1
        headers = {"RateLimit": f'"football";r={self.left};t=52800'}
        if path in self.broken:
            return httpx.Response(500, headers=headers)
        return httpx.Response(200, json=self._content(path, request.url.params), headers=headers)

    def _content(self, path: str, params: httpx.QueryParams) -> dict:
        if match := re.fullmatch(r"/leagues/(\d+)/", path):
            return {"id": int(match[1]), "name": self.leagues[int(match[1])]}
        if match := re.fullmatch(r"/leagues/(\d+)/seasons/", path):
            return {"seasons": [{"id": 7, "year": 2026}, {"id": 1, "year": 2009}]}
        if path == "/events/":
            assert params["season_id"] == "7"  # 2009 is too old
            events, offset = self.events(int(params["league_id"])), int(params["offset"])
            size = min(int(params["limit"]), 20)  # smaller pages than asked: still all read
            return {"count": len(events), "results": events[offset : offset + size]}
        event_id, kind = re.fullmatch(r"/events/(\d+)/([a-z-]+)/", path).groups()
        event = next(e for e in self.events(int(event_id) // 1000) if e["id"] == int(event_id))
        return getattr(self, kind.replace("-", "_"))(event)

    def lineups(self, event: dict) -> dict:
        if self.without_players:
            return {"lineup_status": "unavailable", "lineups": None, "unavailable_players": None}
        sides = {
            side: {"players": [{"id": event[f"{side}_team_id"] * 100 + n} for n in range(11)]}
            for side in ("home", "away")
        }
        absent = {"home": [{"id": 1, "name": "Tizio", "status": "injured"}], "away": []}
        return {"lineup_status": "confirmed", "lineups": sides, "unavailable_players": absent}

    def player_stats(self, event: dict) -> dict:
        if self.without_players:
            return {"player_stats": []}
        rows = []
        for side, goals in (("home", 2), ("away", 1)):
            team = event[f"{side}_team_id"]
            for number in range(12):  # the last one never came on
                rows.append(
                    {
                        "player_id": team * 100 + number,
                        "team_id": team,
                        "minutes_played": 0 if number == 11 else 90,
                        "goals": goals if number == 0 else 0,
                        "total_shots": int(number < 11),
                        "shots_on_target": int(number < 4),
                        "fouls": int(number < 10),
                        "yellow_card": int(number < 2),
                        "red_card": 0,
                    }
                )
        return {"player_stats": rows}

    def stats(self, event: dict) -> dict:
        side = {"total_shots": 12, "shots_on_target": 4, "fouls": 10, "yellow_cards": 2}
        return {"stats": {"home": side | {"red_cards": None}, "away": side | {"red_cards": 0}}}


def run(db, api: FakeBsd, now: datetime = NOW) -> list[str]:
    lines: list[str] = []
    try:
        Download(db, api.client(), now, lines.append).run()
    except BsdStop as stop:
        lines.append(f"{type(stop).__name__} {stop}")
    return lines


# --- Reading ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pasted", [KEY, f"  {KEY} ", f'"{KEY}"', f"Token {KEY}", f"Authorization: Token {KEY}"]
)
def test_the_key_is_accepted_however_it_is_pasted(pasted):
    assert clean_key(pasted) == KEY


@pytest.mark.parametrize("wrong", ["", "   ", "due parole", "chiavè"])
def test_a_wrong_key_is_explained_without_showing_it(wrong):
    with pytest.raises(BsdStop) as stop:
        BsdClient(wrong)
    assert "BSD in backend\\.env" in str(stop.value)
    assert not wrong.strip() or wrong not in str(stop.value)


def test_it_stops_before_the_daily_limit():
    api = FakeBsd()
    api.left = RESERVE + 3
    client = api.client()
    for _ in range(3):
        client.get("/leagues/1/")
    with pytest.raises(DailyLimit):
        client.get("/leagues/1/")
    assert len(api.asked) == 3


def answers(*responses: httpx.Response) -> tuple[BsdClient, list[float]]:
    waits: list[float] = []
    queue = list(responses)
    transport = httpx.MockTransport(lambda _: queue.pop(0) if len(queue) > 1 else queue[0])
    return BsdClient(KEY, transport, sleep=waits.append), waits


def test_too_many_requests_in_a_second_means_waiting_and_trying_again():
    busy = httpx.Response(429, json={"code": "rate_limited"}, headers={"Retry-After": "1"})
    client, waits = answers(busy, httpx.Response(200, json={"ok": 1}))
    assert client.get("/x/") == {"ok": 1}
    assert 2 in waits


def test_an_exhausted_day_is_not_an_error():
    spent = httpx.Response(429, json={"code": "taster_exhausted"}, headers={"Retry-After": "40000"})
    client, _ = answers(spent)
    with pytest.raises(DailyLimit):
        client.get("/x/")
    assert client.requests == 1


def test_a_broken_answer_is_tried_again_and_then_given_up():
    client, _ = answers(httpx.Response(503))
    with pytest.raises(BsdUnavailable, match="errore 503"):
        client.get("/x/")
    assert client.requests == 4


@pytest.mark.parametrize("status", [401, 402, 403])
def test_a_refused_key_stops_everything_without_showing_it(status):
    client, _ = answers(httpx.Response(status, json={"detail": f"bad {KEY}"}))
    with pytest.raises(BsdStop) as stop:
        client.get("/x/")
    assert KEY not in str(stop.value)
    assert client.requests == 1


def test_the_key_never_follows_a_redirect():
    client, _ = answers(httpx.Response(302, headers={"Location": "https://altrove.example/"}))
    with pytest.raises(BsdUnavailable, match="errore 302"):
        client.get("/x/")


# --- Downloading -------------------------------------------------------------------------


def test_everything_is_saved_once_and_never_asked_again(db_session):
    api = FakeBsd()
    run(db_session, api)
    assert db_session.scalar(select(func.count()).select_from(BsdEvent)) == 60
    assert db_session.scalar(select(func.count()).select_from(BsdAnswer)) == 180
    assert len(api.details()) == 180

    api.asked.clear()
    assert "  Serie A 2026/2027: gia' completa" in run(db_session, api)
    assert api.details() == []


def test_it_starts_again_from_where_the_day_ended(db_session):
    api = FakeBsd()
    api.left = RESERVE + 58
    assert run(db_session, api)[-1].startswith("DailyLimit")
    first_day = api.details()
    assert first_day

    api.left, api.asked = 7_500, []
    run(db_session, api)
    assert len(first_day) + len(api.details()) == 180
    assert not set(first_day) & set(api.details())


def test_a_season_without_players_costs_only_a_few_requests(db_session):
    api = FakeBsd()
    api.without_players = True
    log = run(db_session, api)
    assert "  Serie A 2026/2027: BSD non ha dati sui giocatori, la salto" in log
    assert len(api.details()) == 2 * SAMPLE * 3

    # The next day it is not tried again; a month later it is.
    api.asked.clear()
    run(db_session, api)
    assert api.details() == []
    db_session.execute(update(BsdAnswer).values(fetched_at=NOW - timedelta(days=31)))
    api.without_players = False
    run(db_session, api)
    assert len(api.details()) >= 2 * SAMPLE * 2


def test_one_failure_is_skipped_many_in_a_row_stop(db_session):
    api = FakeBsd()
    api.broken = {"/events/4000/stats/"}
    log = run(db_session, api)
    assert "  [SALTATA] /events/4000/stats/: errore 500" in log
    assert db_session.scalar(select(func.count()).select_from(BsdAnswer)) == 179

    db_session.execute(BsdAnswer.__table__.delete())
    api.broken = {
        f"/events/{e['id']}/{k}/"
        for e in api.events(4)
        for k in ("stats", "lineups", "player-stats")
    }
    assert run(db_session, api)[-1].startswith("BsdStop BSD non risponde piu'")


def test_a_league_with_another_name_is_not_downloaded(db_session):
    api = FakeBsd()
    api.leagues[4] = "Brasileirao"
    assert "Brasileirao" in run(db_session, api)[-1]
    assert db_session.scalar(select(func.count()).select_from(BsdEvent)) == 0


def test_what_is_known_before_kickoff_is_kept_apart(db_session):
    api = FakeBsd()
    now = api.first_day - timedelta(days=1)
    run(db_session, api, now)
    kinds = db_session.scalars(select(BsdAnswer.kind).distinct()).all()
    assert kinds == ["lineups-before"]  # none of the matches is over yet
    assert db_session.scalar(select(func.count()).select_from(BsdAnswer)) == 2 * 2


def test_season_label_comes_from_the_match_dates():
    assert (
        season_label([datetime(2024, 8, 17), datetime(2025, 1, 5), datetime(2025, 5, 25)])
        == "2024/2025"
    )
    assert (
        season_label([datetime(2020, 9, 12), datetime(2021, 1, 20), datetime(2021, 5, 23)])
        == "2020/2021"
    )
    assert season_label([datetime(2026, 8, 21), datetime(2026, 12, 28)]) == "2026/2027"


# --- Report --------------------------------------------------------------------------------


def save_our_matches(db, api: FakeBsd) -> None:
    """The same calendar as football-data.co.uk has it: other names, one shot less."""
    competition = Competition(code="EPL", name="Premier League", country="England")
    db.add(competition)
    db.flush()
    season = Season(
        competition_id=competition.id,
        label="2026/2027",
        start_date=date(2026, 8, 1),
        end_date=date(2027, 5, 31),
    )
    teams = [Team(name=f"Squadra {n}", canonical_key=f"bsd-test-{n}") for n in range(TEAMS)]
    db.add_all([season, *teams])
    db.flush()
    for event in api.events(1):
        match = Match(
            season_id=season.id,
            home_team_id=teams[event["home_team_id"] % 100].id,
            away_team_id=teams[event["away_team_id"] % 100].id,
            kickoff_utc=datetime.fromisoformat(event["event_date"]) - timedelta(hours=1),
            status=MatchStatus.FINISHED,
            home_goals_ft=2,
            away_goals_ft=1,
        )
        db.add(match)
        db.flush()
        for is_home in (True, False):
            db.add(
                TeamMatchStats(
                    match_id=match.id,
                    team_id=match.home_team_id if is_home else match.away_team_id,
                    is_home=is_home,
                    shots=11,
                    shots_on_target=4,
                    fouls_committed=10,
                    yellow_cards=2,
                    red_cards=0,
                )
            )
    db.flush()


def test_the_report_counts_what_is_there_and_compares_it(db_session):
    api = FakeBsd()
    save_our_matches(db_session, api)
    run(db_session, api)
    report = build_report(db_session, NOW)
    assert report.isascii() and KEY not in report

    rows = [
        re.split(r"\s{2,}", line)
        for line in report.splitlines()
        if line.startswith("Premier League")
    ]
    assert rows[0][1:] == ["30", "30", "30", "30", "100%", "100%", "100%", "100%"]
    assert rows[1][1:] == [
        "100% (+0,00)",
        "0% (+1,00)",
        *["100% (+0,00)"] * 4,
    ]  # BSD teams: 12 shots
    assert rows[2][1:] == ["100% (+0,00)"] * 6  # BSD players: 11 shots
    assert "Titolari che hanno anche le statistiche: 100%" in report
    assert "senza corrispondenza in football-data: 30" in report  # Serie A, not in our tables here
    assert "Niente: tutto" in report


def test_a_few_days_in_common_do_not_make_the_same_team(db_session):
    api = FakeBsd()
    save_our_matches(db_session, api)
    api.first_day += timedelta(days=66)  # only the last matches of ours fall on the same days
    run(db_session, api, NOW + timedelta(days=90))
    report = build_report(db_session, NOW + timedelta(days=90))
    assert "senza corrispondenza in football-data: 60" in report


def test_the_report_names_the_fields_it_did_not_find(db_session):
    api = FakeBsd()
    original = api.player_stats
    api.player_stats = lambda event: {
        "player_stats": [
            {("shots" if name == "total_shots" else name): value for name, value in row.items()}
            for row in original(event)["player_stats"]
        ]
    }
    run(db_session, api)
    report = build_report(db_session, NOW)
    assert "Campi mai trovati: total_shots" in report
    assert "shots, shots_on_target" in report


def test_the_report_with_nothing_downloaded(db_session):
    assert "Nessuna partita scaricata" in build_report(db_session, NOW)


def test_the_report_says_how_much_is_left(db_session):
    api = FakeBsd()
    api.left = RESERVE + 58
    run(db_session, api)
    assert re.search(r"Ancora \d+ richieste, circa 1 giorno:", build_report(db_session, NOW))


# --- The site --------------------------------------------------------------------------------


def test_the_site_does_not_load_the_bsd_code():
    code = "import sys, app.main; print([m for m in sys.modules if m.startswith('app.bsd')])"
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, cwd=BACKEND
    )
    assert out.stdout.strip() == "[]"
