"""Downloads new data into the database and remembers when each download worked.

Used by `scripts/update_data.py` (every start of the site) and by
`scripts/ingest_football_data.py` (whole history). One failing file never stops
the others; what failed stays visible in `DataUpdate.last_error`.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ingestion.match_ingestion import ingest_historical_match, ingest_upcoming_fixture
from app.models.core import DataUpdate
from app.models.enums import MatchStatus
from app.models.market import Market, MarketOutcome, OddsQuote
from app.models.match import Match
from app.providers.football_data_co_uk.provider import FootballDataCoUkProvider, season_label_for
from app.providers.football_data_org.provider import FootballDataOrgFixtureProvider

COMPETITIONS = ("EPL", "SERIE_A")
FIXTURES = "fixtures"

# The source publishes results twice a week and odds a few times a week.
RESULTS_STALE_AFTER = timedelta(days=3)
ODDS_STALE_AFTER = timedelta(hours=24)
RESULT_OVERDUE_AFTER = timedelta(days=3)


def _plain(exc: Exception) -> str:
    """What went wrong, for someone who doesn't read stack traces."""
    if isinstance(exc, httpx.HTTPStatusError):
        return f"il sito ha risposto con un errore ({exc.response.status_code})"
    if isinstance(exc, httpx.TransportError):
        return f"sito non raggiungibile ({exc})"
    return str(exc)


def _record(db: Session, dataset: str, error: str | None) -> None:
    now = datetime.now(UTC)
    row = db.scalar(select(DataUpdate).where(DataUpdate.dataset == dataset))
    if row is None:
        row = DataUpdate(dataset=dataset)
        db.add(row)
    row.last_attempt_at = now
    row.last_error = error
    if error is None:
        row.last_success_at = now
    db.commit()


def _ingest(db: Session, records: list, ingest_one: Callable, log: Callable[[str], None]) -> int:
    done = 0
    for record in records:
        # A SAVEPOINT per record: one malformed row must not lose the others.
        try:
            with db.begin_nested():
                ingest_one(db, record)
        except Exception as exc:  # noqa: BLE001 — reported, then on to the next row
            log(f"  [SKIP] {record.home_team_name} - {record.away_team_name}: {exc}")
        else:
            done += 1
    db.commit()
    return done


def update_results(
    db: Session,
    provider: FootballDataCoUkProvider,
    competition: str,
    season_label: str,
    log: Callable[[str], None] = print,
) -> bool:
    """One league season: results, statistics (xG too, when published) and odds."""
    is_current = season_label == season_label_for(date.today())
    try:
        records = provider.get_historical_matches(competition, season_label)
    except Exception as exc:  # noqa: BLE001 — network or format problem, reported to the caller
        db.rollback()
        log(f"  [ERRORE] {competition} {season_label}: {_plain(exc)}")
        if is_current:
            _record(db, f"results:{competition}", _plain(exc))
        return False
    done = _ingest(db, records, ingest_historical_match, log)
    if is_current:
        _record(db, f"results:{competition}", None)
    log(f"  [OK] {competition} {season_label}: {done} partite")
    return True


def update_fixtures(
    db: Session, provider: FootballDataCoUkProvider, log: Callable[[str], None] = print
) -> bool:
    """Upcoming matches of both leagues, with their current odds."""
    try:
        records = provider.get_next_fixtures()
    except Exception as exc:  # noqa: BLE001 — network or format problem, reported to the caller
        db.rollback()
        log(f"  [ERRORE] prossime partite: {_plain(exc)}")
        _record(db, FIXTURES, _plain(exc))
        return False
    done = _ingest(db, records, ingest_upcoming_fixture, log)
    _record(db, FIXTURES, None)
    log(f"  [OK] prossime partite con quote: {done}")
    return True


def update_org_fixtures(
    db: Session, provider: FootballDataOrgFixtureProvider, log: Callable[[str], None] = print
) -> None:
    """Optional extra (it needs a free key): the whole next matchday, without odds,
    for when football-data.co.uk hasn't published it yet. Never a reason to warn."""
    if not provider.is_available():
        return
    for competition in COMPETITIONS:
        try:
            records = provider.get_next_matchday_fixtures(competition)
        except Exception as exc:  # noqa: BLE001 — optional source
            log(f"  [SKIP] {competition}, calendario da football-data.org: {_plain(exc)}")
            continue
        done = _ingest(db, records, ingest_upcoming_fixture, log)
        log(f"  [OK] {competition}, calendario da football-data.org: {done} partite")


@dataclass(frozen=True)
class DataStatus:
    results_updated_at: datetime | None
    odds_updated_at: datetime | None
    last_result_at: datetime | None  # kickoff of the latest match with a result
    upcoming_matches: int
    upcoming_with_odds: int
    warnings: list[str] = field(default_factory=list)


def _age(delta: timedelta) -> str:
    hours = int(delta.total_seconds() // 3600)
    return f"{hours} ore" if hours < 48 else f"{hours // 24} giorni"


def data_status(db: Session, now: datetime | None = None) -> DataStatus:
    now = now or datetime.now(UTC)
    updates = {u.dataset: u for u in db.scalars(select(DataUpdate)).all()}
    results = [updates.get(f"results:{c}") for c in COMPETITIONS]
    fixtures = updates.get(FIXTURES)
    # The oldest league decides: "updated" must be true for both.
    result_times = [u.last_success_at if u else None for u in results]
    results_at = None if None in result_times else min(result_times)
    odds_at = fixtures.last_success_at if fixtures else None

    upcoming = select(Match.id).where(Match.status != MatchStatus.FINISHED, Match.kickoff_utc > now)
    with_odds = (
        select(func.count(func.distinct(Market.match_id)))
        .join(MarketOutcome, MarketOutcome.market_id == Market.id)
        .join(OddsQuote, OddsQuote.market_outcome_id == MarketOutcome.id)
        .where(Market.match_id.in_(upcoming), OddsQuote.bookmaker == "Market Average")
    )
    overdue = db.scalar(
        select(func.count())
        .select_from(Match)
        .where(Match.status != MatchStatus.FINISHED, Match.kickoff_utc < now - RESULT_OVERDUE_AFTER)
    )

    warnings = []
    for label, updated_at, limit, rows in (
        ("Risultati", results_at, RESULTS_STALE_AFTER, results),
        ("Quote delle prossime partite", odds_at, ODDS_STALE_AFTER, [fixtures]),
    ):
        if updated_at is None:
            warnings.append(f"{label}: nessun aggiornamento riuscito finora. Chiudi il sito e riavvialo con Porvabet.cmd.")
        elif now - updated_at > limit:
            warnings.append(
                f"{label}: ultimo aggiornamento {_age(now - updated_at)} fa. "
                "Chiudi il sito e riavvialo con Porvabet.cmd."
            )
        elif any(u and u.last_error for u in rows):
            warnings.append(f"{label}: l'ultimo tentativo di aggiornamento non è riuscito, riprova più tardi.")
    if overdue:
        warnings.append(
            f"Partite già passate ma senza risultato: {overdue}. La fonte non l'ha ancora pubblicato, "
            "oppure sono state rinviate."
        )

    return DataStatus(
        results_updated_at=results_at,
        odds_updated_at=odds_at,
        last_result_at=db.scalar(select(func.max(Match.kickoff_utc)).where(Match.status == MatchStatus.FINISHED)),
        upcoming_matches=db.scalar(select(func.count()).select_from(upcoming.subquery())),
        upcoming_with_odds=db.scalar(with_odds),
        warnings=warnings,
    )
