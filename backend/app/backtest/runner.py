"""Walk-forward backtest runner for the Dixon-Coles statistical engine.

No-leakage guarantee: for every match evaluated, the model is fit using ONLY
matches whose kickoff strictly precedes the current evaluation batch's earliest
kickoff (see `_batches_by_matchday_window`). Refitting once per batch (instead of
once per match) is a deliberate compute/precision trade-off — refitting on every
single match is O(n^2) optimizer calls and was not necessary for the ranking
questions this backtest answers (per-risk-level, per-market performance); the
trade-off itself needs no separate exemption from the no-leakage rule, because
matches inside the same batch never see each other's data, only prior batches'.

Only 1X2 and over/under 2.5 are here: the markets with real past odds. The risk
levels are checked by `scripts/risk_level_report.py`, on the final probabilities.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from app.engine.statistical.dixon_coles import DixonColesModel, GoalMatchInput
from app.engine.statistical.market_ratings import (
    PINNACLE_UNRELIABLE_SINCE,
    active_goals_model,
    implied_goals_from_quotes,
)
from app.providers.base.dto import HistoricalMatchRecord

MIN_TRAINING_MATCHES = 80
REFIT_BATCH_DAYS = 7
# Prefer true closing lines (see football_data_co_uk/provider.py) over
# pre-closing quotes: the closing line is the standard, more efficient
# benchmark for backtesting (closest the market gets to "correct" before
# kickoff). Pinnacle is preferred among bookmakers for its historically low
# margins/sharp pricing; Market Average as the next-best broad consensus.
BOOKMAKER_PREFERENCE = [
    "Pinnacle (closing)",
    "Market Average (closing)",
    "Bet365 (closing)",
    "Pinnacle",
    "Market Average",
    "Bet365",
]


@dataclass(frozen=True)
class ResolvedPrediction:
    match_date: date
    home_team: str
    away_team: str
    market_category: str
    outcome_code: str
    probability: float
    bookmaker_odds: float
    won: bool
    is_home_selection: bool


@dataclass(frozen=True)
class Candidate:
    """One outcome with a real price, and the model's probability for it."""

    market_category: str
    outcome_label: str
    probability: float
    bookmaker_odds: float

    @property
    def market_outcome_key(self) -> str:
        return f"{self.market_category}:{self.outcome_label}"


@dataclass(frozen=True)
class MatchCandidates:
    match: HistoricalMatchRecord
    candidates: list[Candidate]


def _to_goal_inputs(matches: list[HistoricalMatchRecord]) -> list[GoalMatchInput]:
    market_goals = implied_goals_from_quotes(
        [(m.kickoff_utc.date(), m.closing_odds_1x2, m.closing_odds_over_under_2_5) for m in matches]
    )
    return [
        GoalMatchInput(
            home_team=m.home_team_name,
            away_team=m.away_team_name,
            home_goals=m.home_goals_ft,
            away_goals=m.away_goals_ft,
            match_date=m.kickoff_utc.date(),
            market_goals=implied,
        )
        for m, implied in zip(matches, market_goals, strict=True)
    ]


def _pick_odds(
    odds_by_bookmaker: dict[str, dict[str, float]], match_date: date
) -> dict[str, float] | None:
    if match_date >= PINNACLE_UNRELIABLE_SINCE:
        odds_by_bookmaker = {
            name: odds for name, odds in odds_by_bookmaker.items() if not name.startswith("Pinnacle")
        }
    if not odds_by_bookmaker:
        return None
    for name in BOOKMAKER_PREFERENCE:
        if name in odds_by_bookmaker:
            return odds_by_bookmaker[name]
    return next(iter(odds_by_bookmaker.values()))


def _batches_by_window(
    matches: list[HistoricalMatchRecord], window_days: int
) -> list[list[HistoricalMatchRecord]]:
    matches = sorted(matches, key=lambda m: m.kickoff_utc)
    if not matches:
        return []
    batches: list[list[HistoricalMatchRecord]] = []
    current: list[HistoricalMatchRecord] = [matches[0]]
    window_start = matches[0].kickoff_utc.date()
    for m in matches[1:]:
        if (m.kickoff_utc.date() - window_start).days >= window_days:
            batches.append(current)
            current = [m]
            window_start = m.kickoff_utc.date()
        else:
            current.append(m)
    batches.append(current)
    return batches


def generate_match_candidates(
    matches: list[HistoricalMatchRecord],
    min_training_matches: int = MIN_TRAINING_MATCHES,
    refit_batch_days: int = REFIT_BATCH_DAYS,
    total_goals_line: float = 2.5,
    model_factory: Callable[[], DixonColesModel] = active_goals_model,
    predict_from: date | None = None,
) -> list[MatchCandidates]:
    """The model's probability for every priced outcome, walking forward.

    `model_factory` chooses the goals model, by default the live one. `predict_from` skips fits and
    predictions for earlier matches, which are still used as training data."""
    all_sorted = sorted(matches, key=lambda m: m.kickoff_utc)
    batches = _batches_by_window(all_sorted, refit_batch_days)

    out: list[MatchCandidates] = []
    # A match's input also carries its own closing odds, so it may join this pool
    # only after its whole batch has been predicted.
    training_pool: list[GoalMatchInput] = []
    all_inputs = _to_goal_inputs(all_sorted)
    seen = 0

    for batch in batches:
        batch_inputs = all_inputs[seen : seen + len(batch)]
        seen += len(batch)
        too_early = predict_from is not None and batch[-1].kickoff_utc.date() < predict_from
        if len(training_pool) < min_training_matches or too_early:
            training_pool.extend(batch_inputs)
            continue

        model = model_factory()
        as_of = batch[0].kickoff_utc.date() - timedelta(days=1)
        model.fit(training_pool, as_of=as_of)

        for m in batch:
            if predict_from is not None and m.kickoff_utc.date() < predict_from:
                continue
            if m.home_team_name not in model.params.teams or m.away_team_name not in model.params.teams:
                continue  # newly promoted / unseen team this batch — skip rather than guess

            candidates = _build_candidates(model, m, total_goals_line)
            if not candidates:
                continue
            out.append(MatchCandidates(match=m, candidates=candidates))

        training_pool.extend(batch_inputs)

    return out


def run_walk_forward_backtest(
    matches: list[HistoricalMatchRecord],
    min_training_matches: int = MIN_TRAINING_MATCHES,
    refit_batch_days: int = REFIT_BATCH_DAYS,
    total_goals_line: float = 2.5,
) -> list[ResolvedPrediction]:
    """Every priced outcome once, with its result."""
    return [
        ResolvedPrediction(
            match_date=mc.match.kickoff_utc.date(),
            home_team=mc.match.home_team_name,
            away_team=mc.match.away_team_name,
            market_category=c.market_category,
            outcome_code=c.outcome_label,
            probability=c.probability,
            bookmaker_odds=c.bookmaker_odds,
            won=_outcome_won(c, mc.match, total_goals_line),
            is_home_selection=c.outcome_label == "HOME",
        )
        for mc in generate_match_candidates(matches, min_training_matches, refit_batch_days, total_goals_line)
        for c in mc.candidates
    ]


def _build_candidates(
    model: DixonColesModel, m: HistoricalMatchRecord, total_goals_line: float
) -> list[Candidate]:
    candidates: list[Candidate] = []

    result_odds = _pick_odds(m.closing_odds_1x2, m.kickoff_utc.date())
    if result_odds:
        probs = model.match_result_probabilities(m.home_team_name, m.away_team_name)
        for code, label in (("H", "HOME"), ("D", "DRAW"), ("A", "AWAY")):
            if code in result_odds:
                candidates.append(Candidate("MATCH_RESULT", label, probs[label], result_odds[code]))

    ou_odds = _pick_odds(m.closing_odds_over_under_2_5, m.kickoff_utc.date())
    if ou_odds:
        probs = model.total_goals_probabilities(m.home_team_name, m.away_team_name, line=total_goals_line)
        for label in ("OVER", "UNDER"):
            if label in ou_odds:
                candidates.append(Candidate("TOTAL_GOALS", label, probs[label], ou_odds[label]))

    return candidates


def _outcome_won(candidate: Candidate, m: HistoricalMatchRecord, total_goals_line: float) -> bool:
    if candidate.market_category == "MATCH_RESULT":
        actual = "HOME" if m.home_goals_ft > m.away_goals_ft else ("AWAY" if m.away_goals_ft > m.home_goals_ft else "DRAW")
        return candidate.outcome_label == actual
    if candidate.market_category == "TOTAL_GOALS":
        total = m.home_goals_ft + m.away_goals_ft
        if candidate.outcome_label == "OVER":
            return total > total_goals_line
        return total < total_goals_line
    raise ValueError(f"Unhandled market category {candidate.market_category!r}")
