"""Does xG improve the goals model? (football-data.co.uk has it since 2026/27.)

    python scripts/compare_xg.py

Rules written before seeing any result:

- Three ways of using it, nothing tuned: xG in place of the goals scored; half
  goals and half xG; xG in place of goals and counted ten times as much.
- Matches predicted: all of 2026/27, each one with the xG of earlier matches only.
- xG goes into the model only if one of them lowers the `1X2 + over/under` log
  loss with the whole interval below zero: 98.3% instead of 95%, because three
  attempts have three chances of looking good by luck.
"""

from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date

import numpy as np
from sqlalchemy import select

from app.backtest.metrics import weekly_interval as interval
from app.db.session import SessionLocal
from app.engine.statistical.market_ratings import MarketRatingsModel
from app.models.match import Match
from app.models.stats import TeamMatchStats
from scripts.compare_goal_models import LEAGUES, MARKETS, load, log_losses, predict

START = date(2026, 7, 1)
VARIANTS = {"model in use": None, "xG": (1.0, 1), "half and half": (0.5, 1), "xG x10": (1.0, 10)}


def load_xg(db) -> dict[tuple, tuple[float, float]]:
    query = select(TeamMatchStats, Match).join(Match, Match.id == TeamMatchStats.match_id)
    query = query.where(TeamMatchStats.is_home, TeamMatchStats.xg.is_not(None), TeamMatchStats.xga.is_not(None))
    return {
        (m.kickoff_utc.date(), m.home_team.name, m.away_team.name): (s.xg, s.xga) for s, m in db.execute(query)
    }


class XgModel(MarketRatingsModel):
    def __init__(self, xg: dict, share: float, count: int) -> None:
        super().__init__()
        self.xg, self.share, self.count = xg, share, count

    def fit(self, matches, as_of=None):
        rho = super().fit(matches, as_of).rho  # low scores can only be counted on real goals
        observed = []
        for m in matches:
            xg = self.xg.get((m.match_date, m.home_team, m.away_team))
            if xg is None:
                observed.append(m)
                continue
            home, away = (
                self.share * x + (1 - self.share) * g
                for x, g in zip(xg, (m.home_goals, m.away_goals), strict=True)
            )
            mixed = replace(m, home_goals=home, away_goals=away)
            observed += [mixed, *[replace(mixed, market_goals=None)] * (self.count - 1)]
        self.params = replace(super().fit(observed, as_of), rho=rho)
        return self.params


def _run(job: tuple) -> list[tuple]:
    league, variant = job
    if variant is None:
        return predict(load(league), MarketRatingsModel, START)
    with SessionLocal() as db:
        xg = load_xg(db)
    return predict(load(league), lambda: XgModel(xg, *variant), START)


def main() -> None:
    jobs = [(league, variant) for variant in VARIANTS.values() for league in LEAGUES]
    with ProcessPoolExecutor(4) as pool:
        results = list(pool.map(_run, jobs))
    predictions = {name: results[i * 2] + results[i * 2 + 1] for i, name in enumerate(VARIANTS)}
    base = predictions.pop("model in use")
    leagues = [league for league, found in zip(LEAGUES, results[:2], strict=True) for _ in found]
    weeks = np.array([f"{league}{m.kickoff_utc:%G%V}" for league, (m, _) in zip(leagues, base, strict=True)])
    before = {market: log_losses(base, market) for market in MARKETS}
    print(f"n={len(base)}  in use: " + "  ".join(f"{k} {v.mean():.4f}" for k, v in before.items()))
    for name, found in predictions.items():
        after = {market: log_losses(found, market) for market in MARKETS}
        shift = np.mean([np.abs(p["MATCH_RESULT"] - q["MATCH_RESULT"]).max() for (_, p), (_, q) in zip(base, found, strict=True)])
        total = sum(after[k] - before[k] for k in MARKETS)
        print(
            f"{name:14} " + "  ".join(f"{k} {v.mean():.4f}" for k, v in after.items())
            + "  difference {:+.5f} [{:+.5f}, {:+.5f}]".format(*interval(total, weeks, level=1 - 0.05 / 3))
            + f"  probabilities move by {shift:.2%} on average"
        )


if __name__ == "__main__":
    main()
