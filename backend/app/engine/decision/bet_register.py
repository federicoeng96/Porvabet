"""Prices typed in by the user, and the register of simulated bets.

No money, no choice to make: every price is recorded, and every selection with a price
counts as a simulated bet of one unit on the site that paid best, at the last price entered
before kickoff. Results and CLV are read from the matches once they are played, so the
register is a check on matches nobody had seen when the price was entered: do the green
prices really do better than the yellow and grey ones?

Where no market average exists to check the model against (corners, cards, fouls,
shots) the value is "not verified": the statistics by family are there to find out
whether it can be trusted.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.backtest.metrics import weekly_interval
from app.engine.decision.count_markets import COUNTED_COLUMNS, count_of
from app.engine.decision.final_probability import REFERENCE_BOOKMAKER, market_fair_probabilities
from app.engine.decision.market_check import NOTHING, check_outcomes
from app.engine.decision.typed_prices import last_odds, market_of
from app.engine.decision.value import MAX_PLAUSIBLE_VALUE, EdgeGrade, edge_grade, expected_value
from app.models.bookmaker import Bookmaker, TypedOdds
from app.models.enums import MarketCategory, MarketFamily
from app.models.market import Market, MarketOutcome, OddsQuote
from app.models.match import Match
from app.models.prediction import AnalysisVersion, Prediction
from app.models.stats import TeamMatchStats

CLOSING_REFERENCE = f"{REFERENCE_BOOKMAKER} (closing)"
MIN_BETS_FOR_INTERVAL = 30


class OddsNotAccepted(ValueError):
    """Why a price can't be recorded, ready to be shown."""


def open_prediction(db: Session, market_outcome_id: int, now: datetime) -> tuple[Prediction, Match]:
    """What the site shows now for a selection of a match that has not started."""
    row = db.execute(
        select(Prediction, Match)
        .join(AnalysisVersion, AnalysisVersion.id == Prediction.analysis_version_id)
        .join(Match, Match.id == AnalysisVersion.match_id)
        .where(Prediction.market_outcome_id == market_outcome_id, AnalysisVersion.is_current)
    ).first()
    if row is None:
        raise OddsNotAccepted("Questa selezione non ha un'analisi: premi AGGIORNA ANALISI e riprova.")
    prediction, match = row
    if match.kickoff_utc <= now:
        raise OddsNotAccepted(f"{match.home_team.name} – {match.away_team.name} è già iniziata.")
    return prediction, match


def save_odds(
    db: Session,
    market_outcome_id: int,
    bookmaker_id: int,
    odds: float | None,
    offered: bool = True,
    now: datetime | None = None,
) -> TypedOdds:
    """`odds` None removes the price; `offered` False says that the site doesn't have it."""
    now = now or datetime.now(UTC)
    prediction, _ = open_prediction(db, market_outcome_id, now)
    if db.get(Bookmaker, bookmaker_id) is None:
        raise OddsNotAccepted("Questo bookmaker non c'è più: ricarica la pagina.")
    entry = TypedOdds(
        market_outcome_id=market_outcome_id,
        bookmaker_id=bookmaker_id,
        decimal_odds=odds if offered else None,
        offered=offered,
        entered_at=now,
        final_probability=prediction.probability,
        market_probability=prediction.market_probability,
    )
    db.add(entry)
    db.flush()
    return entry


def same_line(db: Session, market_outcome_id: int) -> dict[int, Prediction]:
    """What the site shows for every selection of the same market, by outcome."""
    market_id = select(MarketOutcome.market_id).where(MarketOutcome.id == market_outcome_id).scalar_subquery()
    rows = db.scalars(
        select(Prediction)
        .join(MarketOutcome, MarketOutcome.id == Prediction.market_outcome_id)
        .join(AnalysisVersion, AnalysisVersion.id == Prediction.analysis_version_id)
        .where(MarketOutcome.market_id == market_id, AnalysisVersion.is_current)
    )
    return {prediction.market_outcome_id: prediction for prediction in rows}


def best_price(entries: list[TypedOdds], probability: float | None = None) -> TypedOdds | None:
    """The highest price. One too good to be true counts only if there is no other.
    Each price is judged with the probability it was typed in with, unless one is given."""

    def rank(entry: TypedOdds) -> tuple[bool, float]:
        value = expected_value(probability or entry.final_probability, entry.decimal_odds)
        return value <= MAX_PLAUSIBLE_VALUE, entry.decimal_odds

    return max((e for e in entries if e.decimal_odds is not None), key=rank, default=None)


@dataclass(frozen=True)
class RegisterRow:
    match_id: int
    home_team: str
    away_team: str
    kickoff_utc: datetime
    family: MarketFamily
    market_label: str
    outcome_label: str
    entered_at: datetime
    bookmaker: str
    odds: float
    probability: float  # ours, when the price was typed in
    value: float  # computed on the market when there is one (market_check.py)
    grade: EdgeGrade
    verified: bool  # False = only our model says so
    check_odds: bool  # too good to be true: left out of every total
    won: bool | None  # None = result not known yet
    clv: float | None


@dataclass(frozen=True)
class RegisterSummary:
    count: int
    settled: int
    predicted: float | None  # average probability of the settled ones
    observed: float | None  # share of them that won
    profit: float
    roi: float | None
    roi_interval: tuple[float, float] | None  # 95%, None while the bets are too few
    clv: float | None
    clv_interval: tuple[float, float] | None


def register(db: Session) -> list[RegisterRow]:
    """One row per selection with a price typed in, latest matches first. An import brings
    hundreds of prices nobody chose to look at: they are not bets."""
    outcome_ids = list(db.scalars(select(TypedOdds.market_outcome_id).distinct()))
    # Turning a site off must not rewrite the past, so here they all count.
    prices = last_odds(db, outcome_ids, active_only=False, by_hand_only=True)
    entries = {outcome_id: best for outcome_id, rows in prices.items() if (best := best_price(rows))}
    names = {b.id: b.name for b in db.scalars(select(Bookmaker))}
    found = db.execute(
        select(MarketOutcome, Market, Match)
        .join(Market, Market.id == MarketOutcome.market_id)
        .join(Match, Match.id == Market.match_id)
        .options(joinedload(Match.home_team), joinedload(Match.away_team))
        .where(MarketOutcome.id.in_(entries))
        .order_by(Match.kickoff_utc.desc(), MarketOutcome.id)
    ).all()
    closing = _closing_probabilities(db, {market.id for _, market, _ in found})
    checks = check_outcomes(db, entries, active_only=False)
    rows = []
    for outcome, market, match in found:
        entry = entries[outcome.id]
        on_market = checks.get(outcome.id, NOTHING).probability(entry.bookmaker_id, entry.market_probability)
        value = expected_value(entry.final_probability if on_market is None else on_market, entry.decimal_odds)
        fair_closing = closing.get(outcome.id) if is_played(match) else None
        rows.append(
            RegisterRow(
                match_id=match.id,
                home_team=match.home_team.name,
                away_team=match.away_team.name,
                kickoff_utc=match.kickoff_utc,
                family=market_of(market, match).family,
                market_label=market.label,
                outcome_label=outcome.code,
                entered_at=entry.entered_at,
                bookmaker=names[entry.bookmaker_id],
                odds=entry.decimal_odds,
                probability=entry.final_probability,
                value=value,
                grade=edge_grade(value, on_market is not None),
                verified=on_market is not None,
                check_odds=value > MAX_PLAUSIBLE_VALUE,
                won=has_won(db, market, outcome.code, match),
                clv=expected_value(fair_closing, entry.decimal_odds) if fair_closing is not None else None,
            )
        )
    return rows


def is_played(match: Match) -> bool:
    return match.home_goals_ft is not None and match.away_goals_ft is not None


def has_won(db: Session, market: Market, code: str, match: Match) -> bool | None:
    """None = not known: not played yet, or the count is missing from the data."""
    if not is_played(match):
        return None
    home, away = match.home_goals_ft, match.away_goals_ft
    counted = MarketCategory.CORNERS if market.category == MarketCategory.CORNERS_RESULT else market.category
    if counted in COUNTED_COLUMNS:
        stats = db.scalars(select(TeamMatchStats).where(TeamMatchStats.match_id == match.id))
        counts = {s.is_home: count_of(s, counted) for s in stats}
        home, away = counts.get(True), counts.get(False)
        if home is None or away is None:
            return None
    return bool(market_of(market, match).wins(code, home, away))


def _closing_probabilities(db: Session, market_ids: set[int]) -> dict[int, float]:
    """Fair closing probability by outcome id, from the average closing odds."""
    query = (
        select(MarketOutcome, OddsQuote.decimal_odds)
        .join(OddsQuote, OddsQuote.market_outcome_id == MarketOutcome.id)
        .where(MarketOutcome.market_id.in_(market_ids), OddsQuote.bookmaker == CLOSING_REFERENCE)
    )
    markets: dict[int, dict[str, tuple[int, float]]] = {}
    for outcome, odds in db.execute(query):
        markets.setdefault(outcome.market_id, {})[outcome.code] = (outcome.id, odds)
    out = {}
    for prices in markets.values():
        codes = ("OVER", "UNDER") if "OVER" in prices or "UNDER" in prices else ("HOME", "DRAW", "AWAY")
        fair = market_fair_probabilities({code: odds for code, (_, odds) in prices.items()}, codes)
        out.update({prices[code][0]: p for code, p in (fair or {}).items()})
    return out


class Bet(Protocol):
    kickoff_utc: datetime
    odds: float
    probability: float | None
    won: bool | None
    clv: float | None


def summarize(rows: Sequence[Bet]) -> RegisterSummary:
    settled = [r for r in rows if r.won is not None]
    priced = [r for r in settled if r.clv is not None]
    expected = [r.probability for r in settled if r.probability is not None]
    profits = [r.odds * r.won - 1 for r in settled]
    roi, roi_interval = _mean(profits, settled)
    clv, clv_interval = _mean([r.clv for r in priced], priced)
    return RegisterSummary(
        count=len(rows),
        settled=len(settled),
        predicted=float(np.mean(expected)) if expected else None,
        observed=float(np.mean([r.won for r in settled])) if settled else None,
        profit=sum(profits),
        roi=roi,
        roi_interval=roi_interval,
        clv=clv,
        clv_interval=clv_interval,
    )


def _mean(values: list[float], rows: Sequence[Bet]) -> tuple[float | None, tuple[float, float] | None]:
    if not values:
        return None, None
    weeks = np.array([f"{r.kickoff_utc:%G%V}" for r in rows])
    if len(values) < MIN_BETS_FOR_INTERVAL or len(set(weeks)) < 2:
        return float(np.mean(values)), None
    mean, low, high = weekly_interval(np.array(values), weeks)
    return float(mean), (float(low), float(high))
