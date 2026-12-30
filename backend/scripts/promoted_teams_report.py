"""Are the corners of the newly promoted teams predicted worse than those of the others?

    OMP_NUM_THREADS=1 PYTHONPATH=. python scripts/promoted_teams_report.py

Decided before looking at the results:

- Every match is predicted by the live model, fitted again each week on the matches played
  before it, as in `count_line_report.py`.
- Promoted: a team that was not in the league the season before. The first season in the
  data has none.
- Two questions. Is the total of their matches off on average (too many or too few unders)?
  And are the errors on single teams bigger than chance alone would make them?
- A group is wrong beyond chance above 2.7 standard errors, the same limit as for the lines.
- Seasons up to 2024/25 answer; 2025/26 and 2026/27 were already used to check the model and
  are shown on their own.

There are no past bookmakers' prices for corners, so this can say whether the model agrees
with what happened, never whether the market would have done better.
"""

from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import date
from itertools import groupby

import numpy as np
from sqlalchemy import select

from app.db.session import SessionLocal
from app.engine.decision.count_markets import fit_counts, line_probabilities, load_played
from app.engine.decision.markets import MatchMarket
from app.models.core import Competition
from app.models.enums import MarketCategory
from scripts.compare_goal_models import FINAL_FROM
from scripts.count_line_report import JOBS

CORNERS = MarketCategory.CORNERS
LINES = (9.5, 10.5, 11.5)
EARLY_MATCHES = 10  # of the promoted team, in its first season


@dataclass(frozen=True)
class Row:
    league: str
    season: int  # the year it starts
    home: str
    away: str
    promoted: tuple[str, ...]
    played_by_promoted: int  # matches this season of the promoted team with fewer
    expected: tuple[float, float, float]  # home, away, total
    counts: tuple[int, int]
    under: dict[float, float]


def season_of(day: date) -> int:
    return day.year if day.month >= 7 else day.year - 1


def predict_job(job: tuple[str, date, date]) -> list[Row]:
    league, first_day, end = job
    with SessionLocal() as db:
        played = load_played(db, db.scalar(select(Competition.id).where(Competition.code == league)))
    teams = defaultdict(set)
    for m in played:
        teams[season_of(m.day)] |= {m.home_team, m.away_team}
    games = defaultdict(int)
    rows, first = [], played[0].day
    for _, week in groupby(enumerate(played), key=lambda x: (x[1].day - first).days // 7):
        week = list(week)
        start, opening = week[0]
        ratings = fit_counts(CORNERS, played[:start], opening.day) if first_day <= opening.day < end else None
        for _, m in week:
            season = season_of(m.day)
            new = teams[season] - teams[season - 1] if teams[season - 1] else set()
            promoted = tuple(t for t in (m.home_team, m.away_team) if t in new)
            seen = min((games[season, t] for t in promoted), default=0)
            known = ratings and {m.home_team, m.away_team} <= set(ratings.teams)
            if known and CORNERS in m.counts:
                p = line_probabilities(CORNERS, ratings, [m.home_team], [m.away_team])
                rows.append(
                    Row(
                        league, season, m.home_team, m.away_team, promoted, seen,
                        tuple(ratings.expected([m.home_team], [m.away_team])[0]), m.counts[CORNERS],
                        {line: float(p[MatchMarket(CORNERS, line), "UNDER"][0]) for line in LINES},
                    )
                )  # fmt: skip
            games[season, m.home_team] += 1
            games[season, m.away_team] += 1
    return rows


def show(name: str, rows: list[Row]) -> None:
    if not rows:
        print(f"  {name:44s} nessuna partita")
        return
    total = np.array([sum(r.counts) for r in rows])
    error = total - np.array([r.expected[2] for r in rows])
    cells = []
    for line in LINES:
        p = np.array([r.under[line] for r in rows])
        won = total < line
        z = (won - p).sum() / np.sqrt((p * (1 - p)).sum())
        cells.append(f"{100 * p.mean():4.1f}→{100 * won.mean():4.1f} ({z:+.1f})")
    z = error.mean() / (error.std(ddof=1) / np.sqrt(len(rows)))
    print(f"  {name:44s} {len(rows):5d}  corner {error.mean():+.2f} ({z:+.1f})   under " + "  ".join(cells))


def sure_unders(name: str, rows: list[Row]) -> None:
    """The matches like Coventry – Brentford: under 11.5 given at 70% or more."""
    p = np.array([r.under[11.5] for r in rows])
    won = np.array([sum(r.counts) < 11.5 for r in rows])
    sure = p >= 0.70
    if sure.any():
        z = (won - p)[sure].sum() / np.sqrt((p * (1 - p))[sure].sum())
        print(f"  {name:44s} {sure.sum():5d}  previsto {p[sure].mean():.1%}, uscito {won[sure].mean():.1%} ({z:+.1f})")


def team_errors(rows: list[Row], wanted: Callable[[Row, str], bool]) -> list[tuple[float, str, int, float]]:
    """(standard errors, team and season, matches, mean error on the total) for each team."""
    by_team = defaultdict(list)
    for r in rows:
        for team in (r.home, r.away):
            if wanted(r, team):
                by_team[f"{team} {r.season}/{(r.season + 1) % 100:02d}"].append(sum(r.counts) - r.expected[2])
    spread = np.std([sum(r.counts) - r.expected[2] for r in rows])
    return sorted((float(np.mean(e) / spread * np.sqrt(len(e))), t, len(e), float(np.mean(e))) for t, e in by_team.items())


def main() -> None:
    with ProcessPoolExecutor(4) as pool:
        everything = [row for rows in pool.map(predict_job, JOBS) for row in rows]
    print("Tra parentesi gli errori standard: oltre 2,7 non è un caso. Under 9,5, 10,5 e 11,5: previsto→uscito, %.")
    for name, rows in (
        ("Fino al 2024/25", [r for r in everything if r.season < FINAL_FROM.year]),
        ("2025/26 e 2026/27 (già viste)", [r for r in everything if r.season >= FINAL_FROM.year]),
    ):
        new = [r for r in rows if r.promoted]
        others = [r for r in rows if not r.promoted]
        print(f"\n{name}")
        show("senza neopromosse", others)
        show("con una neopromossa", new)
        show(f"  le sue prime {EARLY_MATCHES}", [r for r in new if r.played_by_promoted < EARLY_MATCHES])
        show(f"  dopo le prime {EARLY_MATCHES}", [r for r in new if r.played_by_promoted >= EARLY_MATCHES])
        for league in ("EPL", "SERIE_A"):
            show(f"  {league}", [r for r in new if r.league == league])
        own = np.array([r.counts[t == r.away] - r.expected[t == r.away] for r in new for t in r.promoted])
        faced = np.array([r.counts[t != r.away] - r.expected[t != r.away] for r in new for t in r.promoted])
        print(f"  neopromosse: corner battuti {own.mean():+.2f} rispetto al previsto, concessi {faced.mean():+.2f}")
        print(" Quando il modello dà l'under 11,5 al 70% o più")
        sure_unders("senza neopromosse", others)
        sure_unders("con una neopromossa", new)
        print(" Errore medio per squadra e stagione: 1,0 = solo il caso")
        for label, errors in (
            ("neopromosse", team_errors(rows, lambda r, t: t in r.promoted)),
            ("altre", team_errors(rows, lambda r, t: t not in r.promoted)),
        ):
            z = np.array([e[0] for e in errors])
            print(f"  {label:12s} {len(z):3d} squadre, dispersione {np.sqrt((z**2).mean()):.2f}, oltre 2,7: {(abs(z) > 2.7).sum()}")
            if label == "neopromosse":
                for z_team, team, n, mean in (*errors[:3], *errors[-3:]):
                    print(f"     {team:28s} {n:3d} partite, corner {mean:+.2f} a partita ({z_team:+.1f})")
    print("\nNeopromosse di quest'anno")
    this_year = [r for r in everything if r.season == max(x.season for x in everything)]
    for z_team, team, n, mean in team_errors(this_year, lambda r, t: t in r.promoted):
        print(f"  {team:28s} {n:3d} partite, corner {mean:+.2f} a partita rispetto al previsto ({z_team:+.1f})")


if __name__ == "__main__":
    main()
