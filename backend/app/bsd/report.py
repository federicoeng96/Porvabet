"""The report on the downloaded BSD data: what is there, and how far it is from
football-data.co.uk. Plain characters only, so that it can be pasted anywhere.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from math import ceil
from statistics import mean
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bsd.client import MAX_REQUESTS
from app.bsd.download import (
    KINDS,
    LEAGUE_NAMES,
    LINEUPS_BEFORE,
    finished_matches,
    has_player_data,
    missing,
)
from app.models.bsd import BsdAnswer, BsdEvent
from app.models.core import Competition, Season
from app.models.enums import MatchStatus
from app.models.match import Match
from app.models.stats import TeamMatchStats

ITALY = ZoneInfo("Europe/Rome")
# How much of a team's calendar must be the same: fewer matches could agree by chance.
MIN_SAME_SHARE = 0.6
MIN_SAME_DAYS = 5
MAX_EXAMPLES = 8

# Column of the report, field of the BSD team statistics, of the player rows, and ours.
NUMBERS = (
    ("Tiri", "total_shots", "total_shots", "shots"),
    ("In porta", "shots_on_target", "shots_on_target", "shots_on_target"),
    ("Falli", "fouls", "fouls", "fouls_committed"),
    ("Gialli", "yellow_cards", "yellow_card", "yellow_cards"),
    ("Rossi", "red_cards", "red_card", "red_cards"),
)
PLAYER_FIELDS = ("goals", *(player_field for _, _, player_field, _ in NUMBERS))


@dataclass
class SeasonReport:
    name: str
    finished: int = 0  # on BSD
    ours: int = 0
    paired: int = 0
    downloaded: int = 0  # all three answers received
    lineups: int = 0
    player_stats: int = 0
    team_stats: int = 0
    absences: int = 0
    # Per column: BSD minus football-data, one number per team and match.
    from_teams: dict[str, list[int]] = field(default_factory=lambda: defaultdict(list))
    from_players: dict[str, list[int]] = field(default_factory=lambda: defaultdict(list))
    unpaired: list[str] = field(default_factory=list)


@dataclass
class Checks:
    starters: int = 0
    starters_with_stats: int = 0
    rows: int = 0
    rows_without_id: int = 0
    fields_found: Counter = field(default_factory=Counter)


def build_report(db: Session, now: datetime) -> str:
    checks = Checks()
    seasons: list[SeasonReport] = []
    without_players: list[str] = []
    to_download = 0
    pairs = {competition: _pairs(db, competition) for competition in LEAGUE_NAMES}
    found = db.execute(select(BsdEvent.season, BsdEvent.competition).distinct()).all()
    for season, competition in sorted(map(tuple, found), reverse=True):
        matches = finished_matches(db, competition, season, now)
        if not matches:
            continue
        report = _season_report(db, competition, season, matches, pairs[competition], checks)
        seasons.append(report)
        if report.downloaded and not has_player_data(db, competition, season):
            without_players.append(report.name)
        else:
            to_download += sum(map(len, missing(db, matches, now).values()))
    before = db.scalar(select(func.count()).where(BsdAnswer.kind == LINEUPS_BEFORE)) or 0
    return "\n".join(_lines(seasons, without_players, to_download, before, checks, now)) + "\n"


# --- Reading ---------------------------------------------------------------------------


def _pairs(db: Session, competition: str) -> dict[int, Match]:
    """BSD match id -> our match. Teams are recognised by the days they play on, not by name."""
    ours = db.execute(
        select(Match, Season.label)
        .join(Season, Match.season_id == Season.id)
        .join(Competition)
        .where(Competition.code == competition, Match.status == MatchStatus.FINISHED)
    ).all()
    theirs = db.scalars(
        select(BsdEvent).where(BsdEvent.competition == competition, BsdEvent.status == "finished")
    ).all()
    teams = _same_teams(theirs, [match for match, _ in ours])
    by_teams = {(label, m.home_team_id, m.away_team_id): m for m, label in ours}
    pairs = {
        event.id: by_teams.get(
            (event.season, teams.get(event.home_team_id), teams.get(event.away_team_id))
        )
        for event in theirs
    }
    return {event_id: match for event_id, match in pairs.items() if match}


def _same_teams(theirs: Iterable[BsdEvent], ours: Iterable[Match]) -> dict[int, int]:
    by_day = defaultdict(list)
    for match in ours:
        by_day[_day(match.kickoff_utc)].append(match)
    votes: dict[int, Counter] = defaultdict(Counter)
    played: Counter = Counter()
    for event in theirs:
        same_day = by_day.get(_day(event.kickoff_utc))
        if not same_day:
            continue
        played.update([event.home_team_id, event.away_team_id])
        votes[event.home_team_id].update(match.home_team_id for match in same_day)
        votes[event.away_team_id].update(match.away_team_id for match in same_day)
    best = {team: counter.most_common(1)[0] for team, counter in votes.items()}
    return {
        team: our_team
        for team, (our_team, count) in best.items()
        if count >= max(MIN_SAME_DAYS, MIN_SAME_SHARE * played[team])
    }


def _day(moment: datetime):
    return moment.astimezone(ITALY).date()


def _season_report(
    db: Session,
    competition: str,
    season: str,
    matches: list[int],
    pairs: dict[int, Match],
    checks: Checks,
) -> SeasonReport:
    report = SeasonReport(f"{LEAGUE_NAMES[competition]} {season}", finished=len(matches))
    ours = db.scalars(
        select(Match)
        .join(Season, Match.season_id == Season.id)
        .join(Competition)
        .where(
            Competition.code == competition,
            Season.label == season,
            Match.status == MatchStatus.FINISHED,
        )
    ).all()
    report.ours = len(ours)
    our_stats = {
        (row.match_id, row.is_home): row
        for row in db.scalars(
            select(TeamMatchStats).where(TeamMatchStats.match_id.in_([m.id for m in ours]))
        )
    }
    events = db.scalars(
        select(BsdEvent).where(BsdEvent.id.in_(matches)).order_by(BsdEvent.kickoff_utc)
    ).all()
    for event in events:
        match = pairs.get(event.id)
        answers = {
            row.kind: row.content or {}
            for row in db.execute(
                select(BsdAnswer.kind, BsdAnswer.content).where(
                    BsdAnswer.event_id == event.id, BsdAnswer.kind.in_(KINDS)
                )
            )
        }
        rows = answers.get("player-stats", {}).get("player_stats") or []
        lineups = answers.get("lineups", {})
        report.downloaded += len(answers) == len(KINDS)
        report.lineups += _is_full_lineup(lineups)
        report.player_stats += _is_full_stats(rows, event)
        report.absences += any((lineups.get("unavailable_players") or {}).values())
        team_stats = answers.get("stats", {}).get("stats") or {}
        report.team_stats += bool(team_stats)
        _check(checks, lineups, rows)
        if match is None:
            day = _day(event.kickoff_utc).strftime("%d/%m/%Y")
            report.unpaired.append(f"{event.home_team} - {event.away_team} ({day})")
            continue
        report.paired += 1
        result = ((event.home_goals, match.home_goals_ft), (event.away_goals, match.away_goals_ft))
        if all(goals is not None for side in result for goals in side):
            report.from_teams["Risultato"].append(sum(abs(his - our) for his, our in result))
        for side, is_home, team_id, goals in (
            ("home", True, event.home_team_id, match.home_goals_ft),
            ("away", False, event.away_team_id, match.away_goals_ft),
        ):
            players = [row for row in rows if row.get("team_id") == team_id]
            if players and goals is not None:
                report.from_players["Gol"].append(_total(players, "goals") - goals)
            reference = our_stats.get((match.id, is_home))
            for title, team_field, player_field, our_field in NUMBERS:
                expected = getattr(reference, our_field, None)
                if expected is None:
                    continue
                if (value := (team_stats.get(side) or {}).get(team_field)) is not None:
                    report.from_teams[title].append(value - expected)
                if players:
                    report.from_players[title].append(_total(players, player_field) - expected)
    return report


def _total(players: list[dict], name: str) -> int:
    return sum(int(player.get(name) or 0) for player in players)


def _is_full_lineup(lineups: dict) -> bool:
    sides = lineups.get("lineups") or {}
    return lineups.get("lineup_status") == "confirmed" and all(
        len((sides.get(side) or {}).get("players") or []) == 11 for side in ("home", "away")
    )


def _is_full_stats(rows: list[dict], event: BsdEvent) -> bool:
    """At least 11 players per team with every number, and not all zeros: BSD writes 0 when it
    does not know."""
    for team_id in (event.home_team_id, event.away_team_id):
        played = [
            r for r in rows if r.get("team_id") == team_id and (r.get("minutes_played") or 0) > 0
        ]
        if len(played) < 11 or any(
            row.get(name) is None for row in played for name in PLAYER_FIELDS
        ):
            return False
        if not any(row["total_shots"] for row in played) or not any(row["fouls"] for row in played):
            return False
    return True


def _check(checks: Checks, lineups: dict, rows: list[dict]) -> None:
    checks.rows += len(rows)
    checks.rows_without_id += sum(row.get("player_id") is None for row in rows)
    for row in rows:
        checks.fields_found.update(name for name, value in row.items() if value is not None)
    if not rows:
        return
    with_minutes = {row.get("player_id") for row in rows if (row.get("minutes_played") or 0) > 0}
    for side in (lineups.get("lineups") or {}).values():
        for player in (side or {}).get("players") or []:
            checks.starters += 1
            checks.starters_with_stats += player.get("id") in with_minutes


# --- Writing ---------------------------------------------------------------------------


def _lines(
    seasons: list[SeasonReport],
    without_players: list[str],
    to_download: int,
    before: int,
    checks: Checks,
    now: datetime,
) -> list[str]:
    lines = [f"RAPPORTO DATI GIOCATORI BSD - {now.astimezone(ITALY):%d/%m/%Y %H:%M}"]
    if not seasons:
        return [*lines, "", "Nessuna partita scaricata: guarda il messaggio nella finestra."]

    lines += ["", "1. PARTITE E COMPLETEZZA (percentuali sulle partite scaricate)"]
    titles = ("BSD", "football-data", "abbinate", "scaricate")
    titles += ("formazioni", "giocatori", "squadre", "assenze")
    lines += _table(
        titles,
        [
            (
                s.name,
                s.finished,
                s.ours,
                s.paired,
                s.downloaded,
                *(
                    _share(n, s.downloaded)
                    for n in (s.lineups, s.player_stats, s.team_stats, s.absences)
                ),
            )
            for s in seasons
        ],
    )
    lines += [
        "formazioni = 11 titolari confermati per squadra; giocatori = almeno 11 per squadra con",
        "minuti, gol, tiri, tiri in porta, falli e cartellini; squadre = statistiche di squadra.",
    ]

    explained = "valori uguali su 100, e tra parentesi lo scarto medio (BSD meno football-data)"
    numbers = tuple(title for title, *_ in NUMBERS)
    lines += ["", "2. DIFFERENZE DA FOOTBALL-DATA, STATISTICHE DI SQUADRA", explained]
    lines += _comparison(("Risultato", *numbers), [(s.name, s.from_teams) for s in seasons])
    lines += ["", "3. DIFFERENZE DA FOOTBALL-DATA, SOMMA DEI GIOCATORI", explained]
    lines += _comparison(("Gol", *numbers), [(s.name, s.from_players) for s in seasons])
    lines += ["Gli autogol non risultano ai giocatori: qualche gol in meno e' normale."]

    lines += ["", "4. CONTROLLI"]
    with_stats = _share(checks.starters_with_stats, checks.starters)
    lines += [
        f"- Titolari che hanno anche le statistiche: {with_stats}",
        f"- Righe di giocatori senza numero BSD: {checks.rows_without_id} su {checks.rows}",
        f"- Prossime partite con formazione e assenze salvate prima del via: {before}",
    ]
    absent = [
        name
        for name in ("player_id", "minutes_played", *PLAYER_FIELDS)
        if not checks.fields_found[name]
    ]
    if checks.rows and absent:
        lines.append(f"- Campi mai trovati: {', '.join(absent)}")
        lines.append(f"  Campi presenti: {', '.join(sorted(checks.fields_found))}")
    unpaired = [example for season in seasons for example in season.unpaired]
    lines.append(f"- Partite BSD senza corrispondenza in football-data: {len(unpaired)}")
    lines += [f"  {example}" for example in unpaired[:MAX_EXAMPLES]]

    lines += ["", "5. COSA MANCA"]
    if to_download:
        days = ceil(to_download / MAX_REQUESTS)
        lines.append(
            f"- Ancora {to_download} richieste, circa {days} "
            f"{'giorno' if days == 1 else 'giorni'}: riavvia Dati-Giocatori.cmd ogni giorno."
        )
    else:
        lines.append("- Niente: tutto quello che BSD ha e' stato scaricato.")
    if without_players:
        lines.append(
            f"- Senza dati sui giocatori, saltate dopo una prova: {', '.join(without_players)}"
        )
    return lines


def _comparison(titles: tuple[str, ...], rows: list[tuple[str, dict[str, list[int]]]]) -> list[str]:
    return _table(
        titles, [(name, *(_difference(diffs[t]) for t in titles)) for name, diffs in rows if diffs]
    )


def _difference(differences: list[int]) -> str:
    if not differences:
        return "-"
    equal = _share(differences.count(0), len(differences))
    return f"{equal} ({mean(differences):+.2f})".replace(".", ",")


def _share(part: int, total: int) -> str:
    return f"{100 * part / total:.0f}%" if total else "-"


def _table(titles: tuple[str, ...], rows: list[tuple]) -> list[str]:
    table = [("", *titles), *(tuple(map(str, row)) for row in rows)]
    widths = [max(len(row[i]) for row in table) for i in range(len(titles) + 1)]
    return [
        "  ".join(
            [
                row[0].ljust(widths[0]),
                *(c.rjust(w) for c, w in zip(row[1:], widths[1:], strict=True)),
            ]
        )
        for row in table
    ]
