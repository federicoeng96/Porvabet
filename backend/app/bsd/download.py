"""Downloads matches, line-ups, absences and player statistics of Premier League and Serie A.

It can be interrupted at any time: every match is saved at once, and what is already in the
database is not asked again. A full season of both leagues costs about 2,300 requests out of
the 7,500 a day, so the older seasons take several days: the most recent comes first.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from statistics import median_low

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.bsd.client import BsdClient, BsdStop, BsdUnavailable
from app.models.bsd import BsdAnswer, BsdEvent

LEAGUES = {"SERIE_A": 4, "EPL": 1}  # BSD's ids
LEAGUE_NAMES = {"SERIE_A": "Serie A", "EPL": "Premier League"}
FIRST_SEASON = 2015  # as in the rest of the project

KINDS = ("player-stats", "lineups", "stats")
LINEUPS_BEFORE = "lineups-before"
SETTLED_AFTER = timedelta(hours=24)  # BSD corrects the numbers for a few hours after a match
ASK_AGAIN_AFTER = timedelta(days=30)  # its archive is still being filled
UPCOMING = timedelta(days=7)
TRY_LATER = "Riprova piu' tardi: riparte da dove si e' fermato."
SAMPLE = 20  # matches tried before giving up on a season without player data
MAX_FAILURES = 5  # in a row
REQUIRED = ("id", "event_date", "status", "home_team_id", "home_team", "away_team_id", "away_team")


class Download:
    def __init__(
        self, db: Session, client: BsdClient, now: datetime, log: Callable[[str], None] = print
    ):
        self._db = db
        self._client = client
        self._now = now
        self._log = log
        self._failures = 0  # in a row

    def run(self) -> None:
        for competition in LEAGUES:
            try:
                saved = self._save_matches(competition)
            except BsdUnavailable as exc:
                raise BsdStop(
                    f"BSD non risponde o internet e' assente ({exc}). {TRY_LATER}"
                ) from exc
            self._log(f"  {LEAGUE_NAMES[competition]}: {saved} partite in elenco")
        self._save_upcoming_lineups()
        for season, competition in self._seasons():
            self._save_season(competition, season)

    def _save_matches(self, competition: str) -> int:
        league_id = LEAGUES[competition]
        name = str(self._client.get(f"/leagues/{league_id}/").get("name"))
        if LEAGUE_NAMES[competition].lower() not in name.lower():
            raise BsdStop(
                f"Su BSD il campionato numero {league_id} non e' {LEAGUE_NAMES[competition]} ma "
                f"{name}: va corretto il programma, incolla questo messaggio nella chat."
            )
        saved = 0
        for season in self._client.get(f"/leagues/{league_id}/seasons/").get("seasons") or []:
            started = str(season.get("start_date") or season.get("year") or "")[:4]
            if started.isdigit() and int(started) < FIRST_SEASON:
                continue
            matches = [
                match
                for match in self._client.pages(
                    "/events/", league_id=league_id, season_id=season["id"]
                )
                if all(match.get(field) for field in REQUIRED) and not match.get("replaced_by")
            ]
            if not matches:
                continue
            label = season_label([_kickoff(match) for match in matches])
            for match in matches:
                _upsert(self._db, BsdEvent, _event_values(match, competition, label))
            self._db.commit()
            saved += len(matches)
        return saved

    def _save_upcoming_lineups(self) -> None:
        query = select(BsdEvent.id).where(
            BsdEvent.kickoff_utc > self._now, BsdEvent.kickoff_utc < self._now + UPCOMING
        )
        for event_id in self._db.scalars(query.order_by(BsdEvent.kickoff_utc)).all():
            self._save_answer(event_id, LINEUPS_BEFORE, "lineups")

    def _seasons(self) -> list[tuple[str, str]]:
        """Most recent first."""
        query = select(BsdEvent.season, BsdEvent.competition).distinct()
        first = f"{FIRST_SEASON}/{FIRST_SEASON + 1}"
        seasons = [(season, competition) for season, competition in self._db.execute(query)]
        return sorted((item for item in seasons if item[0] >= first), reverse=True)

    def _save_season(self, competition: str, season: str) -> None:
        name = f"{LEAGUE_NAMES[competition]} {season}"
        finished = finished_matches(self._db, competition, season, self._now)
        todo = missing(self._db, finished, self._now)
        if not todo:
            self._log(f"  {name}: gia' completa")
            return
        if not has_player_data(self._db, competition, season):
            # Is there anything about its players? Only a few matches tell.
            ids = list(todo)
            already_tried = len(finished) - len(ids)
            sample = ids[:: max(1, len(ids) // SAMPLE)][:SAMPLE] if already_tried < SAMPLE else []
            self._save_details(
                {event_id: todo.pop(event_id) for event_id in sample}, f"{name}, prova"
            )
            if not has_player_data(self._db, competition, season):
                self._log(f"  {name}: BSD non ha dati sui giocatori, la salto")
                return
        self._save_details(todo, name)

    def _save_details(self, todo: dict[int, list[str]], name: str) -> None:
        for position, (event_id, kinds) in enumerate(todo.items()):
            if position % 50 == 0:
                left = self._client.left_today
                quota = "" if left is None else f" (richieste rimaste oggi: {left})"
                self._log(f"  {name}: {position} di {len(todo)} partite{quota}")
            for kind in kinds:
                self._save_answer(event_id, kind, kind)

    def _save_answer(self, event_id: int, kind: str, endpoint: str) -> None:
        try:
            answer = self._client.get(f"/events/{event_id}/{endpoint}/")
        except BsdUnavailable as exc:
            self._failures += 1
            self._log(f"  [SALTATA] {exc}")
            if self._failures == MAX_FAILURES:
                raise BsdStop(f"BSD non risponde piu' o internet e' assente. {TRY_LATER}") from exc
            return
        self._failures = 0
        values = {
            "event_id": event_id,
            "kind": kind,
            # An empty answer is saved too, so that it is not asked every day.
            "content": answer if _has_data(answer, endpoint) else None,
            "fetched_at": datetime.now(UTC),
        }
        _upsert(self._db, BsdAnswer, values)
        self._db.commit()


def _has_data(answer: dict, endpoint: str) -> bool:
    if endpoint == "player-stats":
        return bool(answer.get("player_stats"))
    if endpoint == "lineups":  # absences alone are worth keeping
        return bool(answer.get("lineups") or answer.get("unavailable_players"))
    sides = answer.get("stats") or {}
    return any(
        value is not None for side in ("home", "away") for value in (sides.get(side) or {}).values()
    )


def finished_matches(db: Session, competition: str, season: str, now: datetime) -> list[int]:
    """The matches whose numbers BSD no longer corrects, oldest first."""
    query = select(BsdEvent.id).where(
        BsdEvent.competition == competition,
        BsdEvent.season == season,
        BsdEvent.status == "finished",
        BsdEvent.kickoff_utc < now - SETTLED_AFTER,
    )
    return list(db.scalars(query.order_by(BsdEvent.kickoff_utc, BsdEvent.id)))


def missing(db: Session, matches: list[int], now: datetime) -> dict[int, list[str]]:
    """What is still to be asked, for each match that is not complete."""
    query = select(
        BsdAnswer.event_id, BsdAnswer.kind, BsdAnswer.content.is_not(None), BsdAnswer.fetched_at
    ).where(BsdAnswer.event_id.in_(matches))
    done = {
        (event_id, kind)
        for event_id, kind, has_content, fetched_at in db.execute(query)
        if has_content or fetched_at > now - ASK_AGAIN_AFTER
    }
    kinds = {
        event_id: [kind for kind in KINDS if (event_id, kind) not in done] for event_id in matches
    }
    return {event_id: todo for event_id, todo in kinds.items() if todo}


def has_player_data(db: Session, competition: str, season: str) -> bool:
    query = (
        select(BsdAnswer.event_id)
        .join(BsdEvent)
        .where(
            BsdEvent.competition == competition,
            BsdEvent.season == season,
            BsdAnswer.kind.in_(["player-stats", "lineups"]),
            BsdAnswer.content.is_not(None),
        )
    )
    return db.scalar(query.limit(1)) is not None


def season_label(kickoffs: list[datetime]) -> str:
    """ "2024/2025" from the match dates: half a year before the middle one is its first summer."""
    start = (median_low(kickoffs) - timedelta(days=182)).year
    return f"{start}/{start + 1}"


def _event_values(match: dict, competition: str, label: str) -> dict:
    return {
        "id": match["id"],
        "competition": competition,
        "season": label,
        "kickoff_utc": _kickoff(match),
        "status": match["status"],
        "home_team_id": match["home_team_id"],
        "away_team_id": match["away_team_id"],
        "home_team": match["home_team"],
        "away_team": match["away_team"],
        "home_goals": match.get("home_score"),
        "away_goals": match.get("away_score"),
    }


def _kickoff(match: dict) -> datetime:
    kickoff = datetime.fromisoformat(match["event_date"])
    return kickoff if kickoff.tzinfo else kickoff.replace(tzinfo=UTC)


def _upsert(db: Session, model: type[BsdEvent] | type[BsdAnswer], values: dict) -> None:
    keys = [column.name for column in model.__table__.primary_key]
    statement = insert(model).values(values)
    changes = {name: value for name, value in values.items() if name not in keys}
    db.execute(statement.on_conflict_do_update(index_elements=keys, set_=changes))
