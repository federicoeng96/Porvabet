"""Do the risk levels do what they say? One row per level, on past seasons.

    OMP_NUM_THREADS=1 PYTHONPATH=. python scripts/risk_level_report.py

Rules:

- Every match is predicted by the live model fitted only on earlier matches, then
  blended with its average pre-match odds, exactly as in the live analysis. The main
  selection of each level is the one the page would have shown.
- ePlay24 publishes no past odds: the odds used are the average ones for 1X2 and
  over/under 2.5, estimated for every other market.
- ROI only counts selections with real average odds, one unit each. Estimated odds
  come from the probability itself: a ROI on them would prove nothing.
- 95% intervals resample whole weeks of a league.
- 2025/26 and 2026/27 were already used to check the model: shown on their own, not
  new evidence. The choices printed at the end never look at them.
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np

from app.backtest.metrics import weekly_interval
from app.config import settings
from app.engine.decision.final_probability import MODEL_WEIGHT, REFERENCE_BOOKMAKER
from app.engine.decision.goal_markets import (
    MATCH_RESULT,
    OVER_UNDER_2_5,
    WINNING_SCORES,
    outcome_probabilities,
)
from app.engine.decision.risk_level import ESTIMATED, risk_band
from app.engine.decision.selection import build_candidates, build_risk_ladder
from app.engine.statistical.coherent_scores import coherent_score_matrices
from app.engine.statistical.market_ratings import MarketRatingsModel, remove_margin
from scripts.compare_goal_models import FINAL_FROM, LEAGUES, TUNE_FROM, load, odds_of, predict

MIN_RELIABLE = 300  # fewer selections than this say little about a level
MARKETS = {"MATCH_RESULT": MATCH_RESULT, "TOTAL_GOALS": OVER_UNDER_2_5}


def _matches(league: str) -> list[dict]:
    rows = []
    for m, model in predict(load(league), MarketRatingsModel, TUNE_FROM):
        if REFERENCE_BOOKMAKER not in m.closing_odds_1x2 or REFERENCE_BOOKMAKER not in m.closing_odds_over_under_2_5:
            continue
        odds = {name: odds_of(m, name, REFERENCE_BOOKMAKER) for name in MARKETS}
        final = {
            name: MODEL_WEIGHT * model[name] + (1 - MODEL_WEIGHT) * remove_margin(odds[name]) for name in MARKETS
        }
        rows.append(
            {
                "day": m.kickoff_utc.date(), "week": f"{league}{m.kickoff_utc:%G%V}",
                "home": m.home_goals_ft, "away": m.away_goals_ft,
                "target": [*final["MATCH_RESULT"], final["TOTAL_GOALS"][0]],
                "margin": (1 / odds["TOTAL_GOALS"]).sum() - 1,
                "market": {
                    (market, code): float(p)
                    for name, market in MARKETS.items()
                    for code, p in zip(market.codes, remove_margin(odds[name]), strict=True)
                },
                "average": {
                    (market, code): float(price)
                    for name, market in MARKETS.items()
                    for code, price in zip(market.codes, odds[name], strict=True)
                },
            }
        )  # fmt: skip
    return rows


def load_matches() -> list[dict]:
    with ProcessPoolExecutor(len(LEAGUES)) as pool:
        return [row for rows in pool.map(_matches, LEAGUES) for row in rows]


# --- levels -------------------------------------------------------------------


def selections(matches: list[dict]) -> list[dict]:
    """The main selection of every level of every match, with its result."""
    out = []
    scores = coherent_score_matrices(np.array([m["target"] for m in matches]))
    for m, matrix in zip(matches, scores, strict=True):
        probabilities = outcome_probabilities(matrix)
        candidates = build_candidates(probabilities, m["average"], {}, dict.fromkeys(probabilities, True))
        for level in build_risk_ladder(candidates):
            pick = level.main
            if pick is not None:
                out.append(
                    {
                        "level": level.risk_level, "week": m["week"], "odds": pick.odds,
                        "market": m["market"].get((pick.market, pick.code)),
                        "p": pick.probability, "real": pick.odds_source != ESTIMATED,
                        "won": bool(pick.market.wins(pick.code, m["home"], m["away"])),
                        "alternatives": len(level.alternatives),
                    }
                )  # fmt: skip
    return out


def _interval_text(values: np.ndarray, weeks: np.ndarray, scale: float = 100) -> str:
    mean, low, high = (scale * x for x in weekly_interval(values, weeks))
    return f"{mean:+5.1f} [{low:+5.1f}, {high:+5.1f}]"


def verdict(gap_excludes_zero: bool, n: int) -> str:
    if n < MIN_RELIABLE:
        return "pochi casi"
    # One level in twenty ends up here by chance alone.
    return "scarto oltre il caso" if gap_excludes_zero else "ok"


def print_levels(title: str, matches: list[dict]) -> None:
    print(f"\n## {title}: {len(matches)} partite")
    print("liv  quote        selezioni (partite)  quota  previsto  uscito  scarto (punti)         ROI con quote reali")
    rows = selections(matches)
    for level in range(1, len(settings.risk_band_starts) + 1):
        low, high = risk_band(level)
        band = f"{low:.2f}-{high:.2f}" if high else f"da {low:.2f}"
        chosen = [r for r in rows if r["level"] == level]
        if not chosen:
            print(f"{level:3d}  {band:11s}  nessuna")
            continue
        p, won, odds, real = (np.array([r[k] for r in chosen], dtype=float) for k in ("p", "won", "odds", "real"))
        weeks = np.array([r["week"] for r in chosen])
        gap = weekly_interval(won - p, weeks)
        real = real.astype(bool)
        roi = (
            f"{_interval_text((odds * won - 1)[real], weeks[real])} su {real.sum()}"
            if real.sum() >= 30
            else f"– ({real.sum()} quote reali)"
        )
        print(
            f"{level:3d}  {band:11s}  {len(chosen):6d} ({len(chosen) / len(matches):4.0%})      {odds.mean():5.2f}"
            f"   {p.mean():6.1%}  {won.mean():6.1%}  {_interval_text(won - p, weeks)}   {roi}"
            f"   {verdict(gap[1] > 0 or gap[2] < 0, len(chosen))}"
        )


def print_losses(title: str, matches: list[dict]) -> None:
    """The slip's "margine perso stimato" against what was really lost."""
    priced = [r for r in selections(matches) if r["real"]]
    weeks = np.array([r["week"] for r in priced])
    p, market, odds, won = (np.array([r[k] for r in priced], dtype=float) for k in ("p", "market", "odds", "won"))
    print(
        f"\n{title}, perdita per giocata su {len(priced)} selezioni con quota reale:"
        f" stimata col mercato {1 - np.mean(market * odds):.1%},"
        f" con la probabilità finale {1 - np.mean(p * odds):.1%},"
        f" vera {_interval_text(1 - won * odds, weeks)}"
    )


# --- markets ------------------------------------------------------------------


def outcome_table(matches: list[dict], penalty: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Final probability and result of every outcome (matches x outcomes)."""
    targets = np.array([m["target"] for m in matches])
    scores = coherent_score_matrices(targets, *([] if penalty is None else [penalty]))
    home, away = (np.array([m[k] for m in matches]) for k in ("home", "away"))
    p = np.stack([scores[:, cells].sum(axis=1) for cells in WINNING_SCORES.values()], axis=1)
    won = np.stack([market.wins(code, home, away) for market, code in WINNING_SCORES], axis=1)
    return p, won


def print_markets(matches: list[dict]) -> None:
    weeks = np.array([m["week"] for m in matches])
    derived = [i for i, (_, code) in enumerate(WINNING_SCORES) if code in ("OVER", "YES")]

    def losses(penalty: float) -> np.ndarray:
        p, won = outcome_table(matches, penalty)
        return -np.log(np.where(won, p, 1 - p))[:, derived].sum(axis=1)

    print("\nCorrezione dei punteggi alti: log loss dei mercati derivati, differenza da 0")
    base = losses(0.0)
    for penalty in (0.0, 0.01, 0.02, 0.03, 0.04, 0.05):
        loss = losses(penalty)
        print(f"  {penalty:.2f}  {loss.mean():.5f}  {_interval_text(loss - base, weeks, 1000)} millesimi")

    p, won = outcome_table(matches)
    gaps = won.mean(axis=0) - p.mean(axis=0)
    print("\nScarto medio (uscito - previsto, punti)")
    by_category: dict = {}
    for (market, code), gap, mean, freq in zip(WINNING_SCORES, gaps, p.mean(axis=0), won.mean(axis=0), strict=True):
        by_category.setdefault(market.category.value, []).append(abs(gap))
        print(f"  {market.label('casa', 'ospite'):30s} {code:10s} {mean:6.1%} {freq:6.1%} {100 * gap:+.1f}")
    print("\nErrore tipico per mercato (TYPICAL_ERROR)")
    for category, values in by_category.items():
        print(f"  {category:20s} {np.mean(values):.3f}")


def main() -> None:
    matches = load_matches()
    past = [m for m in matches if m["day"] < FINAL_FROM]
    recent = [m for m in matches if m["day"] >= FINAL_FROM]
    print_levels("2017/18-2024/25", past)
    print_levels("2025/26-2026/27 (già viste)", recent)
    print_losses("2017/18-2024/25", past)
    print_losses("2025/26-2026/27 (già viste)", recent)
    print_markets(past)
    print(f"\nMargine medio over/under 2.5 nel 2025/26 e 2026/27: {np.mean([m['margin'] for m in recent]):.1%}")


if __name__ == "__main__":
    main()
