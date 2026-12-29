"""Which corner, card, foul and shot lines can be trusted? One row per line.

    OMP_NUM_THREADS=1 PYTHONPATH=. python scripts/count_line_report.py

Rule, written before looking at the results:

- Every match is predicted by the live model, fitted again each week on the matches
  played before it.
- For each line, the matches of 2017/18-2024/25 are split into five equal groups, from
  the lowest to the highest predicted probability of the over, and by league. The line
  is unreliable if in any of these seven groups what happened is at least 3 points away
  from what was predicted, and more than 2.7 standard errors (with seven groups to look
  at, chance alone does it to one good line in twenty).
- Unreliable lines are never chosen automatically (`UNRELIABLE_MARKETS`), but stay
  visible with a warning.
- 2025/26 and 2026/27 were already used to check the model: shown on their own, they
  take no part in the rule.
"""

from concurrent.futures import ProcessPoolExecutor
from datetime import date
from itertools import groupby

import numpy as np
from sqlalchemy import select

from app.db.session import SessionLocal
from app.engine.decision.count_markets import (
    COUNTED_COLUMNS,
    UNRELIABLE_MARKETS,
    CountPredictor,
    PlayedMatch,
    load_played,
)
from app.engine.decision.markets import COUNT_MARKETS
from app.models.core import Competition
from scripts.compare_goal_models import FINAL_FROM, LEAGUES, TUNE_FROM

MIN_GAP = 0.03
MIN_STANDARD_ERRORS = 2.7
HALFWAY = date(2022, 1, 1)  # only to share the work between more processes
JOBS = [(league, *days) for league in LEAGUES for days in ((TUNE_FROM, HALFWAY), (HALFWAY, date.max))]


def predict_job(job: tuple[str, date, date]) -> list[tuple[str, PlayedMatch, dict]]:
    league, first_day, end = job
    with SessionLocal() as db:
        played = load_played(db, db.scalar(select(Competition.id).where(Competition.code == league)))
    out = []
    first = played[0].day
    for _, week in groupby(enumerate(played), key=lambda x: (x[1].day - first).days // 7):
        week = list(week)
        start, match = week[0]
        if first_day <= match.day < end:
            predictor = CountPredictor(played[:start], match.day)
            out += [(league, m, predictor.predict(m.home_team, m.away_team)) for _, m in week]
    return out


def predict_counts() -> list[tuple[str, PlayedMatch, dict]]:
    """(league, match, {outcome: prediction}) for every match since 2017/18."""
    with ProcessPoolExecutor(4) as pool:
        return [row for rows in pool.map(predict_job, JOBS) for row in rows]


def check(p: np.ndarray, won: np.ndarray, leagues: np.ndarray) -> tuple[list[float], bool]:
    """Gap (happened - predicted) in each group, and whether the line fails."""
    groups = np.array_split(np.argsort(p, kind="stable"), 5) + [np.where(leagues == name)[0] for name in LEAGUES]
    gaps = [float((won[g] - p[g]).mean()) for g in groups]
    errors = [float(np.sqrt((p[g] * (1 - p[g])).mean() / len(g))) for g in groups]
    fails = any(abs(gap) >= MIN_GAP and abs(gap) > MIN_STANDARD_ERRORS * e for gap, e in zip(gaps, errors, strict=True))
    return gaps, fails


def main() -> None:
    rows = predict_counts()
    print("Scarto (uscito - previsto, punti) dell'over nei cinque gruppi, in Serie A e in Premier League")
    failed = []
    for category in COUNTED_COLUMNS:
        known = [r for r in rows if category in r[1].counts and any(m.category == category for m, _ in r[2])]
        leagues, days = np.array([r[0] for r in known]), np.array([r[1].day for r in known])
        home, away = np.array([r[1].counts[category] for r in known]).T
        past = days < FINAL_FROM
        print(f"\n{category.value}: {past.sum()} partite fino al 2024/25, {(~past).sum()} dopo (già viste)")
        for market in (m for m in COUNT_MARKETS if m.category == category):
            p = np.array([r[2][market, "OVER"].probability for r in known])
            won = market.wins("OVER", home, away)
            gaps, fails = check(p[past], won[past], leagues[past])
            if fails:
                failed.append(market)
            print(
                f"  {market.label('casa', 'ospite'):36s} esce {won[past].mean():4.0%} "
                + " ".join(f"{100 * g:+5.1f}" for g in gaps)
                + f"   dopo {100 * (won - p)[~past].mean():+5.1f}"
                + ("   POCO AFFIDABILE" if fails else "")
            )
    print(f"\nPoco affidabili: {len(failed)} linee su {len(COUNT_MARKETS)}")
    for market in failed:
        print(f"  {market.label('casa', 'ospite')}")
    same = set(failed) == UNRELIABLE_MARKETS
    print("UNRELIABLE_MARKETS è " + ("aggiornato." if same else "DA AGGIORNARE."))


if __name__ == "__main__":
    main()
