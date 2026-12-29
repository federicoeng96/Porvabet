"""Walk-forward backtest report on the real data in the DB (BACKTEST_SPEC.md
"Risultati attuali"): model vs closing market, and ROI by model value.

Every outcome is counted once. Aggregates over the 10-level risk ladder are
deliberately not reported: with 5 priced outcomes per match each one fills
exactly 2 levels, so they only measure the bookmaker's margin.

Usage (about 5 minutes per competition; one BLAS thread is ~2x faster here):
    OMP_NUM_THREADS=1 python scripts/backtest_report.py --competitions EPL --since 2025-07-01
"""

import argparse
import sys
from datetime import date
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.backtest.data_loading import load_goal_records, load_season_matches
from app.backtest.metrics import BetRecord, brier_score, log_loss
from app.backtest.runner import MatchCandidates, _outcome_won, generate_match_candidates
from app.db.session import SessionLocal

TOTAL_GOALS_LINE = 2.5
OUTCOMES_PER_MARKET = {"MATCH_RESULT": 3, "TOTAL_GOALS": 2}
VALUE_BANDS = [
    ("tutti gli esiti", -np.inf, np.inf),
    ("valore > 0", 0.0, np.inf),
    ("valore 0-5%", 0.0, 0.05),
    ("valore 5-15%", 0.05, 0.15),
    ("valore > 15%", 0.15, np.inf),
]


def model_vs_market(matches: list[MatchCandidates], market: str) -> tuple[list, list]:
    """Same outcomes scored with the model's probability and with the closing
    price's own implied probability (margin removed proportionally)."""
    model_bets, market_bets = [], []
    for mc in matches:
        priced = [c for c in mc.candidates if c.market_category == market]
        if len(priced) != OUTCOMES_PER_MARKET[market]:
            continue
        overround = sum(1.0 / c.bookmaker_odds for c in priced)
        for c in priced:
            won = _outcome_won(c, mc.match, TOTAL_GOALS_LINE)
            model_bets.append(BetRecord(c.probability, c.bookmaker_odds, won))
            market_bets.append(BetRecord(1.0 / c.bookmaker_odds / overround, c.bookmaker_odds, won))
    return model_bets, market_bets


def roi_with_interval(
    matches: list[MatchCandidates], low: float, high: float, n_resamples: int = 2000
) -> tuple[int, float, float, float]:
    """Flat-stake ROI and 95% bootstrap interval. Whole matches are resampled,
    not single bets: outcomes of the same match are not independent."""
    profit, stakes = [], []
    for mc in matches:
        selected = [
            c for c in mc.candidates if low < c.probability * c.bookmaker_odds - 1.0 <= high
        ]
        if selected:
            stakes.append(len(selected))
            profit.append(
                sum(
                    c.bookmaker_odds * _outcome_won(c, mc.match, TOTAL_GOALS_LINE) - 1.0
                    for c in selected
                )
            )
    if not stakes:
        return 0, np.nan, np.nan, np.nan
    profit_arr, stakes_arr = np.array(profit), np.array(stakes)
    rng = np.random.default_rng(0)
    rois = []
    for _ in range(n_resamples):
        idx = rng.integers(0, len(stakes_arr), len(stakes_arr))
        rois.append(profit_arr[idx].sum() / stakes_arr[idx].sum())
    lower, upper = np.percentile(rois, [2.5, 97.5])
    return int(stakes_arr.sum()), profit_arr.sum() / stakes_arr.sum(), lower, upper


def print_report(title: str, matches: list[MatchCandidates]) -> None:
    print(f"\n## {title}: {len(matches)} partite valutate")
    if not matches:
        return
    for market in OUTCOMES_PER_MARKET:
        model_bets, market_bets = model_vs_market(matches, market)
        print(
            f"  {market:13s} Brier modello {brier_score(model_bets):.4f} / mercato "
            f"{brier_score(market_bets):.4f}   log loss {log_loss(model_bets):.4f} / "
            f"{log_loss(market_bets):.4f}   (esiti: {len(model_bets)})"
        )
    for name, low, high in VALUE_BANDS:
        n, roi, lower, upper = roi_with_interval(matches, low, high)
        print(f"  {name:16s} n={n:6d}  ROI {roi:+.1%}  IC95% [{lower:+.1%}, {upper:+.1%}]")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competitions", nargs="+", default=["EPL", "SERIE_A"])
    parser.add_argument(
        "--since", type=date.fromisoformat, help="also report only matches from this date on"
    )
    args = parser.parse_args()

    for competition in args.competitions:
        db = SessionLocal()
        try:
            records = load_goal_records(db, competition, load_season_matches(db, competition))
        finally:
            db.close()
        evaluated = generate_match_candidates(records)
        print_report(f"{competition}, tutto lo storico", evaluated)
        if args.since:
            recent = [mc for mc in evaluated if mc.match.kickoff_utc.date() >= args.since]
            print_report(f"{competition}, dal {args.since}", recent)


if __name__ == "__main__":
    main()
