"""Imports the prices of many bookmakers from a text, one price per line.

The text is written by the user, or by whoever reads the sites for them: nothing here opens
a site. `read_prices` only reads and says what it understood, line by line; `save_prices`
writes exactly that. Every price is kept with the time it was read, and the one read last
is the one in force (`last_odds`), in whatever order the files arrive.
"""

import csv
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.engine.decision.analysis_runner import outcome_rows
from app.engine.decision.bet_register import market_of
from app.engine.decision.bookmakers import all_bookmakers
from app.engine.decision.markets import MatchMarket, Outcome
from app.ingestion.match_ingestion import canonicalize_team_name, ingest_upcoming_fixture
from app.ingestion.team_names import TeamNames
from app.models.bookmaker import Bookmaker, PriceImport, TypedOdds
from app.models.core import Competition, Season, Team
from app.models.enums import MarketCategory, MatchStatus
from app.models.market import Market, MarketOutcome
from app.models.match import Match
from app.models.prediction import AnalysisVersion, Prediction
from app.providers.base.dto import UpcomingFixtureRecord
from app.providers.football_data_co_uk.provider import season_label_for

COLUMNS = (
    "data", "ora", "campionato", "casa", "ospite", "mercato", "linea", "esito", "bookmaker", "quota", "letta_il",
)  # fmt: skip
TIME_ZONE = ZoneInfo("Europe/Rome")  # of every time in the text
CLOCK_TOLERANCE = timedelta(minutes=5)

COMPETITIONS = {"premier league": "EPL", "serie a": "SERIE_A"}

_WITHOUT_LINE = {
    "1X2": MatchMarket(MarketCategory.MATCH_RESULT),
    "DOPPIA_CHANCE": MatchMarket(MarketCategory.DOUBLE_CHANCE),
    "GOAL_NOGOAL": MatchMarket(MarketCategory.BOTH_TEAMS_TO_SCORE),
    "CORNER_1X2": MatchMarket(MarketCategory.CORNERS_RESULT),
}
# GOL_TOTALI, GOL_CASA, GOL_OSPITE and so on, always with a line.
_COUNTED = {
    "GOL": MarketCategory.TOTAL_GOALS,
    "CORNER": MarketCategory.CORNERS,
    "CARTELLINI": MarketCategory.CARDS,
    "FALLI": MarketCategory.FOULS,
    "TIRI": MarketCategory.SHOTS,
    "TIRI_IN_PORTA": MarketCategory.SHOTS_ON_TARGET,
}
_SIDES = {"TOTALI": None, "CASA": "HOME", "OSPITE": "AWAY"}
WITH_LINE = {f"{what}_{side}": (what, side) for what in _COUNTED for side in _SIDES}
MARKET_NAMES = (*_WITHOUT_LINE, *WITH_LINE)

_RESULT_CODES = {"1": "HOME", "X": "DRAW", "2": "AWAY"}
_CODES = {
    MarketCategory.MATCH_RESULT: _RESULT_CODES,
    MarketCategory.CORNERS_RESULT: _RESULT_CODES,
    MarketCategory.DOUBLE_CHANCE: {"1X": "HOME_DRAW", "X2": "DRAW_AWAY", "12": "HOME_AWAY"},
    MarketCategory.BOTH_TEAMS_TO_SCORE: {"SI": "YES", "NO": "NO"},
}
_OVER_UNDER = {"OVER": "OVER", "UNDER": "UNDER"}


class TextNotReadable(ValueError):
    """Why the text as a whole can't be used, ready to be shown."""


class _RowRejected(ValueError):
    """Why one line can't be used, ready to be shown."""


@dataclass(frozen=True)
class Rejected:
    line: int  # in the text, from 1
    text: str
    reason: str


@dataclass(eq=False)
class ImportedMatch:
    competition: str
    season: str
    home_team: str
    away_team: str
    kickoff_utc: datetime  # the one Porvabet uses
    match: Match | None  # None = not in Porvabet yet
    kickoff_in_text: datetime

    @property
    def is_new(self) -> bool:
        return self.match is None


@dataclass(frozen=True)
class PriceRow:
    match: ImportedMatch
    market: MatchMarket
    code: str
    bookmaker: Bookmaker
    odds: float
    read_at: datetime
    already_there: bool  # the same price, read at the same time


@dataclass
class PricesRead:
    rows: list[PriceRow] = field(default_factory=list)
    rejected: list[Rejected] = field(default_factory=list)
    unknown_bookmakers: list[str] = field(default_factory=list)

    @property
    def to_save(self) -> list[PriceRow]:
        return [row for row in self.rows if not row.already_there]

    @property
    def matches(self) -> list[ImportedMatch]:
        return sorted({row.match for row in self.rows}, key=lambda m: (m.kickoff_utc, m.home_team))


def read_prices(db: Session, text: str, now: datetime | None = None) -> PricesRead:
    """Writes nothing."""
    reader = _Reader(db, now or datetime.now(UTC))
    out = PricesRead()
    unknown: Counter[str] = Counter()
    for number, raw, values in _lines(text):
        try:
            out.rows.append(reader.row(values))
        except _RowRejected as exc:
            out.rejected.append(Rejected(number, raw, str(exc)))
            if values is not None and reader.bookmaker(values["bookmaker"]) is None:
                unknown[values["bookmaker"]] += 1
    out.unknown_bookmakers = [name for name, _ in unknown.most_common() if name]
    return out


def save_prices(db: Session, read: PricesRead, now: datetime | None = None) -> PriceImport:
    """Creates the matches that are missing, then writes every price that is not there yet."""
    now = now or datetime.now(UTC)
    new_matches = [m for m in read.matches if m.is_new]
    for new in new_matches:
        names = canonicalize_team_name(f"{new.home_team} {new.away_team}")
        new.match = ingest_upcoming_fixture(
            db,
            UpcomingFixtureRecord(
                new.competition, new.season, new.kickoff_utc, new.home_team, new.away_team,
                external_ref=f"import:{new.competition}:{new.season}:{names}",
            ),
        )  # fmt: skip
    record = PriceImport(
        imported_at=now,
        saved=len(read.to_save),
        already_there=len(read.rows) - len(read.to_save),
        rejected=len(read.rejected),
        new_matches=len(new_matches),
    )
    db.add(record)
    db.flush()

    wanted: dict[int, dict[Outcome, None]] = {}
    for row in read.to_save:
        wanted.setdefault(row.match.match.id, {})[row.market, row.code] = None
    ids = {
        (match_id, *outcome): saved.id
        for match_id, outcomes in wanted.items()
        for outcome, saved in outcome_rows(db, db.get(Match, match_id), outcomes).items()
    }
    predictions = {
        p.market_outcome_id: p
        for p in db.scalars(
            select(Prediction)
            .join(AnalysisVersion, AnalysisVersion.id == Prediction.analysis_version_id)
            .where(AnalysisVersion.is_current, AnalysisVersion.match_id.in_(wanted))
        )
    }
    for row in read.to_save:
        outcome_id = ids[row.match.match.id, row.market, row.code]
        prediction = predictions.get(outcome_id)
        db.add(
            TypedOdds(
                market_outcome_id=outcome_id,
                bookmaker_id=row.bookmaker.id,
                decimal_odds=row.odds,
                offered=True,
                entered_at=row.read_at,
                import_id=record.id,
                final_probability=prediction.probability if prediction else None,
                market_probability=prediction.market_probability if prediction else None,
            )
        )
    db.flush()
    return record


def _lines(text: str):
    """(line number, line, value of each column) of every price; no values when the number
    of columns is wrong. The first line may give the columns in another order."""
    lines = [(i, line) for i, line in enumerate(text.removeprefix("\ufeff").splitlines(), 1) if line.strip()]
    if not lines:
        raise TextNotReadable("Non c'è nessuna riga da leggere.")
    first = lines[0][1]
    delimiter = ";" if ";" in first else "\t"  # tabs when it is copied from a spreadsheet
    header = [name.strip().casefold() for name in first.split(delimiter)]
    if {"bookmaker", "quota"} & set(header):
        missing = [name for name in COLUMNS if name not in header]
        if missing:
            raise TextNotReadable(f"Nella prima riga mancano queste colonne: {', '.join(missing)}.")
        lines = lines[1:]
        if not lines:
            raise TextNotReadable("C'è solo la riga dei titoli, nessuna quota.")
    elif len(header) == len(COLUMNS):
        header = list(COLUMNS)
    else:
        raise TextNotReadable(f"Formato non riconosciuto. La prima riga deve essere: {';'.join(COLUMNS)}")
    for number, line in lines:
        (values,) = csv.reader([line], delimiter=delimiter)
        same_length = len(values) == len(header)
        yield number, line, dict(zip(header, (v.strip() for v in values), strict=True)) if same_length else None


def _plain(name: str) -> str:
    """ "E-Play 24" and "eplay24" are the same site."""
    return "".join(c for c in name.casefold() if c.isalnum())


class _Reader:
    """Everything the lines are checked against, read once."""

    def __init__(self, db: Session, now: datetime) -> None:
        self.db, self.now = db, now
        self.bookmakers = {_plain(b.name): b for b in all_bookmakers(db)}
        self.teams = TeamNames(db.scalars(select(Team.name)))
        self.seasons: dict[tuple[str, str], dict[tuple[str, str], Match]] = {}
        self.matches: dict[tuple, ImportedMatch] = {}
        self.seen: dict[ImportedMatch, set[tuple]] = {}

    def bookmaker(self, name: str) -> Bookmaker | None:
        return self.bookmakers.get(_plain(name))

    def row(self, values: dict[str, str] | None) -> PriceRow:
        if values is None:
            raise _RowRejected(f"non ha {len(COLUMNS)} colonne")
        market, code = _outcome(values["mercato"], values["linea"], values["esito"])
        odds = _price(values["quota"])
        bookmaker = self.bookmaker(values["bookmaker"])
        if bookmaker is None:
            raise _RowRejected(f"bookmaker non in elenco: {values['bookmaker'] or 'manca il nome'}")
        read_at = _time(values["letta_il"], "ora di lettura")
        match = self._match(values)
        if read_at > self.now + CLOCK_TOLERANCE:
            raise _RowRejected("ora di lettura nel futuro")
        if read_at >= match.kickoff_utc:
            raise _RowRejected("letta a partita iniziata")

        key = (market, code, bookmaker.id, read_at, odds)
        seen = self.seen[match]
        already_there = key in seen
        seen.add(key)
        return PriceRow(match, market, code, bookmaker, odds, read_at, already_there)

    def _match(self, values: dict[str, str]) -> ImportedMatch:
        key = tuple(values[c] for c in ("campionato", "casa", "ospite", "data", "ora"))
        if key not in self.matches:
            found = self._find_match(*key)
            # Two spellings of the same match are one match.
            same = [m for m in self.seen if (m.season, m.home_team, m.away_team) == (found.season, found.home_team, found.away_team)]
            self.matches[key] = same[0] if same else found
            if not same:
                self.seen[found] = self._prices_there(found.match) if found.match else set()
        return self.matches[key]

    def _find_match(self, league: str, home: str, away: str, day: str, hour: str) -> ImportedMatch:
        competition = COMPETITIONS.get(" ".join(league.casefold().split()))
        if competition is None:
            raise _RowRejected(f"campionato non gestito: {league or 'manca'} (solo Premier League e Serie A)")
        kickoff = _time(f"{day} {hour}", "data o ora della partita")
        home, away = self._team(home), self._team(away)
        if home == away:
            raise _RowRejected("casa e ospite sono la stessa squadra")

        season = season_label_for(kickoff.date())
        known = self._season(competition, season)
        match = known.get((home, away))
        if match is not None:
            if match.status == MatchStatus.FINISHED:
                raise _RowRejected("partita già giocata")
            return ImportedMatch(competition, season, home, away, match.kickoff_utc, match, kickoff)
        reverse = known.get((away, home))
        if reverse is not None and abs(reverse.kickoff_utc - kickoff) < timedelta(days=2):
            raise _RowRejected(f"casa e ospite invertite: in Porvabet è {away} – {home}")
        if kickoff <= self.now:
            raise _RowRejected("partita già iniziata, e in Porvabet non c'è")
        return ImportedMatch(competition, season, home, away, kickoff, None, kickoff)

    def _team(self, name: str) -> str:
        found = self.teams.find(name)
        if found is None:
            closest = self.teams.closest(name)
            hint = f" (forse {closest}?)" if closest else ""
            raise _RowRejected(f"squadra non riconosciuta: {name or 'manca il nome'}{hint}")
        return found

    def _season(self, competition: str, season: str) -> dict[tuple[str, str], Match]:
        if (competition, season) not in self.seasons:
            home, away = aliased(Team), aliased(Team)
            found = self.db.execute(
                select(home.name, away.name, Match)
                .join(Match, Match.home_team_id == home.id)
                .join(away, away.id == Match.away_team_id)
                .join(Season, Season.id == Match.season_id)
                .join(Competition, Competition.id == Season.competition_id)
                .where(Competition.code == competition, Season.label == season)
            )
            self.seasons[competition, season] = {(h, a): match for h, a, match in found}
        return self.seasons[competition, season]

    def _prices_there(self, match: Match) -> set[tuple]:
        found = self.db.execute(
            select(Market, MarketOutcome.code, TypedOdds)
            .join(MarketOutcome, MarketOutcome.market_id == Market.id)
            .join(TypedOdds, TypedOdds.market_outcome_id == MarketOutcome.id)
            .where(Market.match_id == match.id)
        )
        return {
            (market_of(market, match), code, price.bookmaker_id, price.entered_at, price.decimal_odds)
            for market, code, price in found
        }


def _outcome(name: str, line: str, outcome: str) -> Outcome:
    wanted = "_".join(name.upper().replace("-", " ").replace("_", " ").split())
    if wanted in _WITHOUT_LINE:
        market = _WITHOUT_LINE[wanted]
        if line:
            raise _RowRejected(f"{wanted} non ha una linea, ma c'è scritto {line}")
    elif wanted in WITH_LINE:
        what, side = WITH_LINE[wanted]
        number = _number(line)
        if number is None or number % 1 != 0.5:
            raise _RowRejected(f"linea non valida: {line or 'manca'} (deve finire con ,5)")
        category, team = _COUNTED[what], _SIDES[side]
        if category == MarketCategory.TOTAL_GOALS and team:
            category = MarketCategory.TEAM_GOALS
        market = MatchMarket(category, number, team)
    else:
        raise _RowRejected(f"mercato non riconosciuto: {name or 'manca'}")
    code = _CODES.get(market.category, _OVER_UNDER).get(outcome.upper().replace("Ì", "I"))
    if code is None:
        raise _RowRejected(f"esito non valido per {wanted}: {outcome or 'manca'}")
    return market, code


def _price(text: str) -> float:
    odds = _number(text)
    if odds is None or not 1 < odds <= 1000:  # same limits as a price typed in
        raise _RowRejected(f"quota non valida: {text or 'manca'}")
    return odds


def _number(text: str) -> float | None:
    """ "2,5" and "2.5" are the same number."""
    whole, _, rest = text.replace(",", ".").partition(".")
    return float(f"{whole}.{rest or 0}") if whole.isascii() and whole.isdigit() and (not rest or rest.isdigit()) else None


def _time(text: str, what: str) -> datetime:
    try:
        return datetime.strptime(text, "%d/%m/%Y %H:%M").replace(tzinfo=TIME_ZONE).astimezone(UTC)
    except ValueError:
        raise _RowRejected(f"{what} non valida: {text.strip() or 'manca'} (serve gg/mm/aaaa oo:mm)") from None
