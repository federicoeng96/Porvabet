"""How much the model should count next to the market, and what that is worth.

    python scripts/blend_and_simulate.py

Rules written before seeing any result:

- Market fair price: average pre-match odds of all bookmakers, margin removed.
- Final probability = w x model + (1 - w) x market. One weight for both leagues
  and both markets, the one with the lowest `1X2 + over/under` log loss in
  2017/18-2024/25 among 0, 0.05, ... 1. Zero means the model adds nothing.
  2025/26 and 2026/27 never take part in the choice.
- ePlay24 publishes no past odds, so Bet365 (pre-match) stands in for it: one unit
  on every outcome whose Bet365 odds are above the fair price, against one unit on
  every outcome. Two fair prices: the market's alone, and the final probability. The
  prices above the final one are green on the site; the last two lines are the yellow
  and the grey ones.
- CLV: Bet365 odds x closing probability (average closing odds, margin removed) - 1.
  Closing averages start in 2019/20, so the simulation does too.
- 95% intervals resample whole weeks of a league.
- 2025/26 and 2026/27 were already used to check the model: they are shown on their
  own and are not new evidence.
"""

import itertools
from concurrent.futures import ProcessPoolExecutor
from datetime import date

import numpy as np

from app.backtest.metrics import weekly_interval as interval
from app.config import settings
from app.engine.statistical.market_ratings import MarketRatingsModel, remove_margin
from scripts.compare_goal_models import (
    FINAL_FROM,
    LEAGUES,
    MARKETS,
    TUNE_FROM,
    has_all_odds,
    load,
    odds_of,
    predict,
    winner,
)

WEIGHTS = np.arange(21) / 20
CLOSING_FROM = date(2019, 7, 1)
MIN_BETS_TO_COMPARE = 30


def _rows(league: str) -> list[dict]:
    """One row per match and market, with everything both studies need."""
    rows = []
    for m, model in predict(load(league), MarketRatingsModel, TUNE_FROM):
        for market in MARKETS:
            odds = m.closing_odds_1x2 if market == "MATCH_RESULT" else m.closing_odds_over_under_2_5
            if "Market Average" not in odds:
                continue
            row = {
                "league": league, "market": market, "day": m.kickoff_utc.date(),
                "week": f"{league}{m.kickoff_utc:%G%V}", "match": id(m),
                "winner": winner(m, market), "model": model[market],
                "fair": remove_margin(odds_of(m, market, "Market Average")),
            }  # fmt: skip
            if has_all_odds(m) and "Bet365" in odds:
                row["bet365"] = odds_of(m, market, "Bet365")
                row["closing"] = remove_margin(odds_of(m, market, "Market Average (closing)"))
            rows.append(row)
    return rows


def blend(row: dict, weight: float) -> np.ndarray:
    return weight * row["model"] + (1 - weight) * row["fair"]


def losses(rows: list[dict], weight: float) -> np.ndarray:
    return np.array([-np.log(blend(r, weight)[r["winner"]]) for r in rows])


def loss_table(rows: list[dict], best: float) -> None:
    """Per match: over/under counts next to the 1X2 of the same match."""
    n = len({(r["league"], r["match"]) for r in rows})
    weeks = np.array([r["week"] for r in rows])
    first = np.array([r["market"] == "MATCH_RESULT" for r in rows], dtype=float)
    print(f"  {n} matches; 1X2 + over/under log loss per match, by weight of the model")
    curve = [losses(rows, w).sum() / n for w in WEIGHTS]
    print("  " + "  ".join(f"{w:.2f}:{x:.4f}" for w, x in zip(WEIGHTS, curve, strict=True)))
    for name, other in (("market alone", 0.0), ("model alone", 1.0)):
        difference = losses(rows, best) - losses(rows, other)
        print("  weight {:.2f} - {}: {:+.5f} [{:+.5f}, {:+.5f}]".format(best, name, *interval(difference, weeks, first)))


def _is_between(values: np.ndarray, low: float, high: float) -> np.ndarray:
    return (values >= low) & (values <= high)


def simulate(rows: list[dict], weight: float) -> None:
    rows = [r for r in rows if "bet365" in r]
    strategies = {
        "every outcome": lambda r: np.ones(len(r["bet365"]), dtype=bool),
        "above market fair price": lambda r: r["bet365"] * r["fair"] > 1,
        "above final fair price": lambda r: r["bet365"] * blend(r, weight) > 1,
        "yellow": lambda r: _is_between(r["bet365"] * blend(r, weight) - 1, -settings.yellow_max_loss, 0),
        "grey": lambda r: r["bet365"] * blend(r, weight) - 1 < -settings.yellow_max_loss,
    }
    for markets in (tuple(MARKETS), *((m,) for m in MARKETS)):
        print("  " + " + ".join(markets))
        chosen = [r for r in rows if r["market"] in markets]
        everything = None
        for name, picks in strategies.items():
            bets = [
                (r["week"], r["bet365"][i] * (i == r["winner"]) - 1, r["bet365"][i] * r["closing"][i] - 1, r["bet365"][i])
                for r in chosen
                for i in np.flatnonzero(picks(r))
            ]
            if not bets:
                print(f"    {name:24} bets=0")
                continue
            weeks, profit, clv, odds = (np.array(c) for c in zip(*bets, strict=True))
            line = (
                f"    {name:24} bets={len(bets):6}  mean odds {odds.mean():5.2f}  "
                + "ROI {:+.2%} [{:+.2%}, {:+.2%}]  ".format(*interval(profit, weeks))
                + "CLV {:+.2%} [{:+.2%}, {:+.2%}]".format(*interval(clv, weeks))
            )
            if everything is None:
                everything = (weeks, profit, clv)
            elif len(bets) < MIN_BETS_TO_COMPARE:
                line += "  too few bets to compare"
            else:
                line += "  minus every outcome: ROI {:+.2%} [{:+.2%}, {:+.2%}]".format(
                    *difference_interval(weeks, profit, everything[0], everything[1])
                ) + " CLV {:+.2%} [{:+.2%}, {:+.2%}]".format(
                    *difference_interval(weeks, clv, everything[0], everything[2])
                )
            print(line)


def difference_interval(weeks_a, a, weeks_b, b) -> tuple:
    """Mean of a - mean of b, same resampled weeks for both."""
    labels, cluster = np.unique(np.concatenate([weeks_a, weeks_b]), return_inverse=True)
    k, cluster_a, cluster_b = len(labels), cluster[: len(a)], cluster[len(a) :]
    parts = [np.bincount(cluster_a, a, k), np.bincount(cluster_a, minlength=k),
             np.bincount(cluster_b, b, k), np.bincount(cluster_b, minlength=k)]  # fmt: skip
    draws = np.random.default_rng(0).integers(0, k, (10_000, k))
    sa, na, sb, nb = (p[draws].sum(1) for p in parts)
    return a.mean() - b.mean(), *np.percentile(sa / na - sb / nb, [2.5, 97.5])


def main() -> None:
    with ProcessPoolExecutor(2) as pool:
        rows = list(itertools.chain(*pool.map(_rows, LEAGUES)))
    past = [r for r in rows if r["day"] < FINAL_FROM]
    seen = [r for r in rows if r["day"] >= FINAL_FROM]
    best = float(WEIGHTS[np.argmin([losses(past, w).sum() for w in WEIGHTS])])
    print(f"WEIGHT OF THE MODEL, chosen on 2017/18-2024/25: {best:.2f}")
    loss_table(past, best)
    for league, market in itertools.product(LEAGUES, MARKETS):
        part = [r for r in past if (r["league"], r["market"]) == (league, market)]
        only = WEIGHTS[np.argmin([losses(part, w).sum() for w in WEIGHTS])]
        print(f"    {league} {market}: its own best would be {only:.2f} (for information, not used)")
    print("\nSAME WEIGHT ON 2025/26-2026/27 (already seen, not new evidence)")
    loss_table(seen, best)
    print("\nBET365 IN PLACE OF EPLAY24, 2019/20-2024/25")
    simulate([r for r in past if r["day"] >= CLOSING_FROM], best)
    print("\nBET365 IN PLACE OF EPLAY24, 2025/26-2026/27 (already seen, not new evidence)")
    simulate(seen, best)


if __name__ == "__main__":
    main()
