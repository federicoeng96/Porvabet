"""Do the risk levels do what they say? One table per family of markets, on past seasons.

    OMP_NUM_THREADS=1 PYTHONPATH=. python scripts/risk_level_report.py

Rules:

- Every match is predicted by the live models fitted only on earlier matches; the goals
  one is then blended with the average pre-match odds, exactly as in the live analysis.
  The selections are the ones the site would have shown: with the filter on "Tutti", and
  on each family.
- ePlay24 publishes no past odds: the odds used are the average ones for 1X2 and
  over/under 2.5, estimated for every other market.
- ROI only counts selections with real average odds, one unit each. Estimated odds
  come from the probability itself: a ROI on them would prove nothing.
- 95% intervals resample whole weeks of a league.
- 2025/26 and 2026/27 were already used to check the model: shown on their own, not
  new evidence. The choices printed at the end never look at them.
"""

from bisect import bisect_left, bisect_right
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat

import numpy as np

from app.backtest.metrics import weekly_interval
from app.config import settings
from app.engine.decision.count_markets import UNRELIABLE_MARKETS
from app.engine.decision.final_probability import (
    MODEL_WEIGHT,
    REFERENCE_BOOKMAKER,
    league_goal_probabilities,
)
from app.engine.decision.markets import (
    COUNT_MARKETS,
    MATCH_RESULT,
    OVER_UNDER_2_5,
    WINNING_SCORES,
    outcome_probabilities_by_match,
)
from app.engine.decision.risk_level import ESTIMATED, risk_band
from app.engine.decision.selection import Usual, build_candidates, build_risk_ladders, pairings
from app.engine.statistical.coherent_scores import coherent_score_matrices
from app.engine.statistical.market_ratings import MarketRatingsModel, remove_margin
from app.models.enums import MarketFamily
from scripts.compare_goal_models import FINAL_FROM, LEAGUES, TUNE_FROM, load, odds_of, predict
from scripts.count_line_report import JOBS, predict_job

MIN_RELIABLE = 300  # fewer selections than this say little about a level
MARKETS = {"MATCH_RESULT": MATCH_RESULT, "TOTAL_GOALS": OVER_UNDER_2_5}
FAMILY_NAMES = {
    None: "Tutti",
    MarketFamily.RESULT: "Risultato",
    MarketFamily.GOALS: "Gol",
    MarketFamily.CORNERS: "Corner",
    MarketFamily.CARDS: "Cartellini",
    MarketFamily.FOULS: "Falli",
    MarketFamily.SHOTS: "Tiri",
}


def _usual_goals(models: list[MarketRatingsModel], records: list) -> list[dict]:
    """What is usual in the league for each goals market, for each fitted model."""
    played = [(m.kickoff_utc.date(), m.home_team_name, m.away_team_name) for m in records]
    days = [day for day, _, _ in played]
    out = []
    for model in models:
        known = played[: bisect_right(days, model.params.training_cutoff)]
        league = league_goal_probabilities(model, *pairings(known))
        out.append({outcome: Usual.among(p) for outcome, p in league.items()})
    return out


def _matches(league: str) -> list[dict]:
    models: list[MarketRatingsModel] = []

    def factory() -> MarketRatingsModel:
        models.append(MarketRatingsModel())
        return models[-1]

    records = sorted(load(league), key=lambda m: m.kickoff_utc)
    predictions = predict(records, factory, TUNE_FROM)
    cutoffs, usual = [m.params.training_cutoff for m in models], _usual_goals(models, records)
    rows = []
    for m, model in predictions:
        if REFERENCE_BOOKMAKER not in m.closing_odds_1x2 or REFERENCE_BOOKMAKER not in m.closing_odds_over_under_2_5:
            continue
        odds = {name: odds_of(m, name, REFERENCE_BOOKMAKER) for name in MARKETS}
        final = {
            name: MODEL_WEIGHT * model[name] + (1 - MODEL_WEIGHT) * remove_margin(odds[name]) for name in MARKETS
        }
        day = m.kickoff_utc.date()
        rows.append(
            {
                "day": day, "week": f"{league}{m.kickoff_utc:%G%V}",
                "key": (day, m.home_team_name, m.away_team_name),
                "home": m.home_goals_ft, "away": m.away_goals_ft,
                "target": [*final["MATCH_RESULT"], final["TOTAL_GOALS"][0]],
                "usual": usual[bisect_left(cutoffs, day) - 1],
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
    """Every match with the final probabilities of all its markets."""
    with ProcessPoolExecutor(4) as pool:
        goals, counted = pool.map(_matches, LEAGUES), pool.map(predict_job, JOBS)
        matches = [row for rows in goals for row in rows]
        counts = {(m.day, m.home_team, m.away_team): (m.counts, found) for rows in counted for _, m, found in rows}
    scores = coherent_score_matrices(np.array([m["target"] for m in matches]))
    goals = {outcome: p.tolist() for outcome, p in outcome_probabilities_by_match(scores).items()}
    for i, m in enumerate(matches):
        m["counts"], m["count_predictions"] = counts[m["key"]]
        m["goals"] = {outcome: p[i] for outcome, p in goals.items()}
    return matches


# --- levels -------------------------------------------------------------------


def _match_selections(m: dict) -> list[dict]:
    """The selections of every level of one match, with their results."""
    # The counts of a match with no result for them can't be checked.
    counts = {
        o: c for o, c in m["count_predictions"].items() if o[0].category in m["counts"] and o[0] not in UNRELIABLE_MARKETS
    }
    probabilities = m["goals"] | {o: c.probability for o, c in counts.items()}
    candidates = build_candidates(
        probabilities,
        m["average"],
        {},
        {o: o in m["goals"] for o in probabilities},
        m["usual"] | {o: c.usual for o, c in counts.items()},
    )
    return [
        {
            "filter": family, "rank": rank, "level": level.risk_level, "week": m["week"], "day": m["day"],
            "family": pick.market.family, "market": pick.market, "code": pick.code,
            "odds": pick.odds, "fair": m["market"].get((pick.market, pick.code)),
            "p": pick.probability, "real": pick.odds_source != ESTIMATED,
            "won": bool(pick.market.wins(pick.code, *m["counts"].get(pick.market.category, (m["home"], m["away"])))),
        }
        for family, ladder in build_risk_ladders(candidates).items()
        for level in ladder
        for rank, pick in enumerate(level.picks, start=1)
    ]  # fmt: skip


def selections(matches: list[dict]) -> list[dict]:
    with ProcessPoolExecutor(4) as pool:
        return [row for rows in pool.map(_match_selections, matches, chunksize=100) for row in rows]


def _interval_text(values: np.ndarray, weeks: np.ndarray, scale: float = 100) -> str:
    mean, low, high = (scale * x for x in weekly_interval(values, weeks))
    return f"{mean:+5.1f} [{low:+5.1f}, {high:+5.1f}]"


def verdict(gap_excludes_zero: bool, n: int) -> str:
    if n < MIN_RELIABLE:
        return "pochi casi"
    # One level in twenty ends up here by chance alone.
    return "scarto oltre il caso" if gap_excludes_zero else "ok"


def _level_text(chosen: list[tuple], n_matches: int) -> str:
    p, won, odds = (np.array(x, dtype=float) for x in list(zip(*chosen, strict=True))[:3])
    weeks = np.array([week for *_, week in chosen])
    gap = weekly_interval(won - p, weeks)
    return (
        f"{len(chosen):5d} ({len(chosen) / n_matches:4.0%})    {odds.mean():5.2f}   {p.mean():6.1%}  {won.mean():6.1%}"
        f"  {_interval_text(won - p, weeks)}   {verdict(gap[1] > 0 or gap[2] < 0, len(chosen))}"
    )


def print_levels(title: str, rows: list[dict], n_matches: int) -> None:
    """Main selections: predicted against happened."""
    print(f"\n## {title}: {n_matches} partite")
    groups: dict[tuple, list] = {}
    for r in rows:
        if r["rank"] == 1:
            groups.setdefault((r["filter"], r["level"]), []).append((r["p"], r["won"], r["odds"], r["week"]))
    levels = range(1, len(settings.risk_band_starts) + 1)
    with ProcessPoolExecutor(4) as pool:
        lines = dict(zip(groups, pool.map(_level_text, groups.values(), repeat(n_matches)), strict=True))
    for family, name in FAMILY_NAMES.items():
        print(f"\n{name}\nliv  quote        casi (partite)  quota  previsto  uscito  scarto (punti)")
        for level in levels:
            low, high = risk_band(level)
            band = f"{low:.2f}-{high:.2f}" if high else f"da {low:.2f}"
            print(f"{level:3d}  {band:11s}  {lines.get((family, level), 'nessuna')}")


def print_variety(rows: list[dict]) -> None:
    """Which families the selections of "Tutti" come from, level by level."""
    names = list(FAMILY_NAMES.values())[1:]
    print("\nFamiglia della selezione principale con il filtro su Tutti\nliv  " + "  ".join(f"{n:>10s}" for n in names))
    main = [r for r in rows if r["filter"] is None and r["rank"] == 1]
    for level in (*range(1, len(settings.risk_band_starts) + 1), None):
        found = Counter(r["family"] for r in main if level in (None, r["level"]))
        shares = "  ".join(f"{found[f] / max(sum(found.values()), 1):10.0%}" for f in MarketFamily)
        print(f"{level or 'tot':>3}  {shares}")


def print_returns(title: str, rows: list[dict]) -> None:
    """ROI with real prices, and the slip's "margine perso stimato" against it."""
    priced = [r for r in rows if r["real"] and r["rank"] == 1 and r["filter"] in (MarketFamily.RESULT, MarketFamily.GOALS)]
    weeks = np.array([r["week"] for r in priced])
    p, fair, odds, won = (np.array([r[k] for r in priced], dtype=float) for k in ("p", "fair", "odds", "won"))
    print(
        f"\n{title}, perdita per giocata su {len(priced)} selezioni di risultato e gol con quota reale:"
        f" stimata col mercato {1 - np.mean(fair * odds):.1%},"
        f" con la probabilità finale {1 - np.mean(p * odds):.1%},"
        f" vera {_interval_text(1 - won * odds, weeks)}"
    )


# --- goals markets ------------------------------------------------------------


def outcome_table(matches: list[dict], penalty: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Final probability and result of every goals outcome (matches x outcomes)."""
    targets = np.array([m["target"] for m in matches])
    scores = coherent_score_matrices(targets, *([] if penalty is None else [penalty]))
    home, away = (np.array([m[k] for m in matches]) for k in ("home", "away"))
    p = np.stack(list(outcome_probabilities_by_match(scores).values()), axis=1)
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
    rows = selections(matches)
    for title, found in (("2017/18-2024/25", past), ("2025/26-2026/27 (già viste)", recent)):
        days = {m["day"] for m in found}
        chosen = [r for r in rows if r["day"] in days]
        print_levels(title, chosen, len(found))
        print_variety(chosen)
        print_returns(title, chosen)
    print_markets(past)
    print(f"\nLinee escluse dalla scelta automatica: {len(UNRELIABLE_MARKETS)} su {len(COUNT_MARKETS)}")
    print(f"Margine medio over/under 2.5 nel 2025/26 e 2026/27: {np.mean([m['margin'] for m in recent]):.1%}")


if __name__ == "__main__":
    main()
