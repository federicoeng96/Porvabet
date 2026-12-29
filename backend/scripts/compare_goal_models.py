"""Current goals model against `MarketRatingsModel`, on the same matches.

    python scripts/compare_goal_models.py tune       # seasons 2017/18-2024/25 only
    python scripts/compare_goal_models.py compare    # final check: 2025/26 + 2026/27

Rules written before any result of the new model was seen:

- Parameters are chosen by `tune`, which never loads a match of the final check.
  One set of parameters for both leagues, lowest `1X2 + over/under` log loss.
- `compare` is run once on the final check. The new model is switched on only if
  its mean `1X2 + over/under` log loss per match, both leagues together, is lower
  and the 95% interval of the paired difference is entirely below zero, and if no
  single league/market is significantly worse.
- Intervals resample whole weeks (per league), because matches predicted by the
  same fit are not independent.
- Bets: one unit on every outcome where probability x average pre-match odds > 1.
  CLV compares those odds with the average closing odds, margin removed.
"""

import argparse
import itertools
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from functools import partial

import numpy as np

from app.backtest.data_loading import load_goal_records, load_season_matches
from app.backtest.runner import generate_match_candidates
from app.db.session import SessionLocal
from app.engine.statistical.dixon_coles import DixonColesModel
from app.engine.statistical.market_ratings import MarketRatingsModel, remove_margin

LEAGUES = ("SERIE_A", "EPL")
TUNE_FROM = date(2017, 7, 1)  # the first two seasons are only training data
FINAL_FROM = date(2025, 7, 1)
MARKETS = {"MATCH_RESULT": ("HOME", "DRAW", "AWAY"), "TOTAL_GOALS": ("OVER", "UNDER")}


def load(league: str, before: date | None = None) -> list:
    with SessionLocal() as db:
        matches = load_season_matches(db, league)
        if before is not None:
            matches = [m for m in matches if m.kickoff_utc.date() < before]
        return load_goal_records(db, league, matches)


def predict(records: list, factory, predict_from: date) -> list[tuple]:
    """[(match, {market: probabilities})] for every match both markets are priced."""
    out = []
    for mc in generate_match_candidates(records, model_factory=factory, predict_from=predict_from):
        p = {c.market_outcome_key: c.probability for c in mc.candidates}
        if len(p) == 5:
            out.append((mc.match, {k: np.array([p[f"{k}:{o}"] for o in v]) for k, v in MARKETS.items()}))
    return out


def winner(match, market: str) -> int:
    if market == "TOTAL_GOALS":
        return 0 if match.home_goals_ft + match.away_goals_ft > 2 else 1
    return 0 if match.home_goals_ft > match.away_goals_ft else 1 if match.home_goals_ft == match.away_goals_ft else 2


def log_losses(predictions: list[tuple], market: str) -> np.ndarray:
    return np.array([-np.log(p[market][winner(m, market)]) for m, p in predictions])


def odds_of(match, market: str, bookmaker: str) -> np.ndarray:
    if market == "MATCH_RESULT":
        return np.array([match.closing_odds_1x2[bookmaker][o] for o in "HDA"])
    return np.array([match.closing_odds_over_under_2_5[bookmaker][o] for o in ("OVER", "UNDER")])


def has_all_odds(match) -> bool:
    """The closing average starts in 2019/20; the final check has it everywhere."""
    return all(
        book in odds
        for book in ("Market Average", "Market Average (closing)")
        for odds in (match.closing_odds_1x2, match.closing_odds_over_under_2_5)
    )


def interval(
    values: np.ndarray, weeks: np.ndarray, sizes: np.ndarray | None = None, level: float = 0.95
) -> tuple:
    """Mean of `values` (or sum(values) / sum(sizes)) and its bootstrap interval."""
    sizes = np.ones(len(values)) if sizes is None else sizes
    _, cluster = np.unique(weeks, return_inverse=True)
    totals, counts = np.bincount(cluster, values), np.bincount(cluster, sizes)
    draws = np.random.default_rng(0).integers(0, len(totals), (10_000, len(totals)))
    means = totals[draws].sum(1) / counts[draws].sum(1)
    return totals.sum() / counts.sum(), *np.percentile(means, [50 - 50 * level, 50 + 50 * level])


# --- tune ---------------------------------------------------------------------

_records: dict[str, list] = {}


def _load_for_tuning() -> None:
    for league in LEAGUES:
        _records[league] = load(league, before=FINAL_FROM)


def _score(config: tuple) -> tuple:
    losses = []
    for league in LEAGUES:
        predictions = predict(_records[league], partial(MarketRatingsModel, *config), TUNE_FROM)
        losses.append([log_losses(predictions, market).mean() for market in MARKETS])
    return config, np.array(losses)


def tune(args) -> None:
    grid = list(itertools.product(args.market_weight, args.market_half_life, args.goals_half_life, args.shrinkage))
    with ProcessPoolExecutor(args.workers, initializer=_load_for_tuning) as pool:
        results = sorted(pool.map(_score, grid), key=lambda r: r[1].sum())
    print("weight  market_hl  goals_hl  shrink |  sum     | SA 1X2   SA O/U   EPL 1X2  EPL O/U")
    for config, losses in results[: args.top]:
        cells = "   ".join(f"{x:.4f}" for x in losses.ravel())
        print("{:6g} {:10g} {:9g} {:7g}".format(*config), f"| {losses.sum() / 2:.5f}  | {cells}")


# --- compare ------------------------------------------------------------------


def _predict_league(job: tuple) -> list[tuple]:
    league, factory, start, end = job
    return predict(load(league, before=end), factory, start)


def compare(args) -> None:
    new = MarketRatingsModel
    jobs = [(league, factory, args.start, args.end) for league in LEAGUES for factory in (DixonColesModel, new)]
    with ProcessPoolExecutor(args.workers) as pool:
        results = [[x for x in found if has_all_odds(x[0])] for found in pool.map(_predict_league, jobs)]
    current = dict(zip(LEAGUES, results[0::2], strict=True))
    new = dict(zip(LEAGUES, results[1::2], strict=True))

    print(f"{args.start} -> {args.end or 'today'}\n")
    joint, all_weeks = [], []
    for league in LEAGUES:
        matches = [m for m, _ in current[league]]
        assert [m.kickoff_utc for m in matches] == [m.kickoff_utc for m, _ in new[league]]
        weeks = np.array([f"{league}{m.kickoff_utc:%G%V}" for m in matches])
        all_weeks.append(weeks)
        joint.append(0.0)
        for market in MARKETS:
            before, after = log_losses(current[league], market), log_losses(new[league], market)
            joint[-1] = joint[-1] + after - before
            quoted = [
                log_losses([(m, {market: remove_margin(odds_of(m, market, book))}) for m in matches], market)
                for book in ("Market Average", "Market Average (closing)")
            ]
            print(
                f"{league:8} {market:12} n={len(matches)}  current {before.mean():.4f}  new {after.mean():.4f}  "
                f"pre-match {quoted[0].mean():.4f}  closing {quoted[1].mean():.4f}"
            )
            for label, difference in (
                ("new - current", after - before),
                ("current - pre-match", before - quoted[0]),
                ("new - pre-match", after - quoted[0]),
                ("current - closing", before - quoted[1]),
                ("new - closing", after - quoted[1]),
            ):
                print("    {:20} {:+.4f}  [{:+.4f}, {:+.4f}]".format(label, *interval(difference, weeks)))
    decision = interval(np.concatenate(joint), np.concatenate(all_weeks))
    print("\nDECISION  1X2 + over/under, both leagues, new - current: {:+.4f}  [{:+.4f}, {:+.4f}]\n".format(*decision))

    for name, predictions in (("current", current), ("new", new)):
        for leagues, markets in [((x,), (y,)) for x in LEAGUES for y in MARKETS] + [(LEAGUES, tuple(MARKETS))]:
            rows = []
            for league, market in itertools.product(leagues, markets):
                for m, p in predictions[league]:
                    odds = odds_of(m, market, "Market Average")
                    fair_closing = remove_margin(odds_of(m, market, "Market Average (closing)"))
                    for i in np.flatnonzero(p[market] * odds > 1.0):
                        profit = odds[i] * (i == winner(m, market)) - 1.0
                        rows.append((f"{league}{m.kickoff_utc:%G%V}", profit, odds[i] * fair_closing[i] - 1.0, odds[i]))
            weeks, profit, clv, odds = (np.array(column) for column in zip(*rows, strict=True))
            print(
                f"{name:8} {'+'.join(leagues):13} {'+'.join(markets):25} bets={len(rows):5}  mean odds {odds.mean():5.2f}  "
                + "ROI {:+.1%} [{:+.1%}, {:+.1%}]  ".format(*interval(profit, weeks))
                + "CLV {:+.2%} [{:+.2%}, {:+.2%}]".format(*interval(clv, weeks))
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workers", type=int, default=4)
    commands = parser.add_subparsers(required=True)
    t = commands.add_parser("tune")
    t.add_argument("--market-weight", type=float, nargs="+", default=[0, 4, 16, 64, 256])
    t.add_argument("--market-half-life", type=float, nargs="+", default=[15, 30, 60, 120])
    t.add_argument("--goals-half-life", type=float, nargs="+", default=[385])
    t.add_argument("--shrinkage", type=float, nargs="+", default=[2])
    t.add_argument("--top", type=int, default=30)
    t.set_defaults(run=tune)
    c = commands.add_parser("compare")
    c.add_argument("--start", type=date.fromisoformat, default=FINAL_FROM)
    c.add_argument("--end", type=date.fromisoformat, default=None)
    c.set_defaults(run=compare)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
