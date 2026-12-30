"""The register of the prices found out of line: each one is a simulated bet of one unit.

They are recorded by themselves at every import, and when the user confirms one on the site.
Prices typed in by hand are not recorded before that: a 22.50 written for 2.25 would be the
best "error" of all.

The CLV compares the price with the last ones read on the other bookmakers before kickoff,
without margin. It needs a later import: checked against the prices it came from, every
signal would look good.
"""

import enum
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.engine.decision.bet_register import OddsNotAccepted, has_won
from app.engine.decision.price_errors import (
    FoundSignal,
    SignalGrade,
    check_prices,
    fair_prices,
    probabilities_total,
)
from app.engine.decision.typed_prices import last_odds, market_of
from app.engine.decision.value import expected_value
from app.models.bookmaker import Bookmaker, PriceSignal, TypedOdds
from app.models.market import Market, MarketOutcome
from app.models.match import Match
from app.models.prediction import AnalysisVersion, Prediction


class SignalStatus(enum.StrEnum):
    CONFIRMED = "CONFIRMED"  # the user saw it on the site
    GONE = "GONE"  # the user went to look and it was not there: it could not be played


def our_probabilities(db: Session, outcome_ids: Iterable[int]) -> dict[int, float]:
    """What the site shows now, for the selections the engine prices."""
    rows = db.execute(
        select(Prediction.market_outcome_id, Prediction.probability)
        .join(AnalysisVersion, AnalysisVersion.id == Prediction.analysis_version_id)
        .where(AnalysisVersion.is_current, Prediction.market_outcome_id.in_(outcome_ids))
    )
    return dict(rows.tuples().all())


def recorded(db: Session, outcome_ids: Iterable[int]) -> set[tuple[int, int, str]]:
    """(selection, site, grade) of the signals already in the register, but for those that
    were gone: if one comes back it is a new one."""
    rows = db.execute(
        select(PriceSignal.market_outcome_id, PriceSignal.bookmaker_id, PriceSignal.grade).where(
            PriceSignal.market_outcome_id.in_(outcome_ids),
            PriceSignal.status.is_distinct_from(SignalStatus.GONE),
        )
    )
    return set(rows.tuples().all())


def record_signals(db: Session, signals: list[FoundSignal], now: datetime | None = None) -> int:
    """Adds the ones not in the register yet, once per grade. Returns how many are new."""
    outcome_ids = [s.outcome.id for s in signals]
    known, ours = recorded(db, outcome_ids), our_probabilities(db, outcome_ids)
    new = [s for s in signals if (s.outcome.id, s.price.bookmaker_id, s.grade) not in known]
    for signal in new:
        db.add(
            PriceSignal(
                market_outcome_id=signal.outcome.id,
                bookmaker_id=signal.price.bookmaker_id,
                grade=signal.grade,
                found_at=now or datetime.now(UTC),
                read_at=signal.price.entered_at,
                compared_until=signal.compared_until,
                decimal_odds=signal.price.decimal_odds,
                above_average=signal.above_average,
                proportional_probability=signal.fair.proportional if signal.fair else None,
                power_probability=signal.fair.power if signal.fair else None,
                our_probability=ours.get(signal.outcome.id),
            )
        )
    db.flush()
    return len(new)


def record_check(
    db: Session, market_outcome_id: int, bookmaker_id: int, still_there: bool, now: datetime | None = None
) -> TypedOdds:
    """The user went back to the site: the price is still there, or it is gone. Either way it
    is a new reading, made now, and the register knows."""
    now = now or datetime.now(UTC)
    prices = last_odds(db, [market_outcome_id]).get(market_outcome_id, [])
    old = next((p for p in prices if p.bookmaker_id == bookmaker_id and p.decimal_odds is not None), None)
    if old is None:
        raise OddsNotAccepted("Questa quota non è più quella in vigore: ricarica la pagina.")
    match = db.scalar(
        select(Match)
        .join(Market, Market.match_id == Match.id)
        .join(MarketOutcome, MarketOutcome.market_id == Market.id)
        .where(MarketOutcome.id == market_outcome_id)
    )
    if match.kickoff_utc <= now:
        raise OddsNotAccepted(f"{match.home_team.name} – {match.away_team.name} è già iniziata.")
    entry = TypedOdds(
        market_outcome_id=market_outcome_id,
        bookmaker_id=bookmaker_id,
        decimal_odds=old.decimal_odds if still_there else None,
        offered=True,
        entered_at=max(now, old.entered_at),
        import_id=old.import_id,
        final_probability=old.final_probability,
        market_probability=old.market_probability,
    )
    db.add(entry)
    db.flush()

    if still_there:
        same = (market_outcome_id, bookmaker_id)
        found = check_prices(db, now, [match.id]).signals
        record_signals(db, [s for s in found if (s.outcome.id, s.price.bookmaker_id) == same], now)
    # One seen on the site before going away could be played: it stays confirmed.
    unchecked = db.scalars(
        select(PriceSignal).where(
            PriceSignal.market_outcome_id == market_outcome_id,
            PriceSignal.bookmaker_id == bookmaker_id,
            PriceSignal.status.is_(None),
        )
    )
    for signal in unchecked:
        signal.status = SignalStatus.CONFIRMED if still_there else SignalStatus.GONE
    db.flush()
    return entry


@dataclass(frozen=True)
class SignalRow:
    market_outcome_id: int
    match_id: int
    home_team: str
    away_team: str
    kickoff_utc: datetime
    market_label: str
    outcome_label: str
    bookmaker: str
    grade: SignalGrade
    status: SignalStatus | None
    found_at: datetime
    read_at: datetime
    odds: float
    probability: float | None  # of the other bookmakers, average of the two methods
    advantage: tuple[float, float] | None
    our_probability: float | None
    started: bool
    won: bool | None  # None = result not known yet
    clv: float | None
    closing_at: datetime | None  # when the last of the closing prices was read


def signal_register(db: Session, now: datetime | None = None) -> list[SignalRow]:
    """Latest matches first."""
    now = now or datetime.now(UTC)
    found = db.execute(
        select(PriceSignal, MarketOutcome, Market, Match, Bookmaker.name)
        .join(MarketOutcome, MarketOutcome.id == PriceSignal.market_outcome_id)
        .join(Market, Market.id == MarketOutcome.market_id)
        .join(Match, Match.id == Market.match_id)
        .join(Bookmaker, Bookmaker.id == PriceSignal.bookmaker_id)
        .options(joinedload(Match.home_team), joinedload(Match.away_team))
        .order_by(Match.kickoff_utc.desc(), Match.id, PriceSignal.id)
    ).all()
    lines = _lines(db, {market.id for _, _, market, _, _ in found})
    # Turning a site off must not rewrite the past, so here they all count.
    prices = last_odds(db, [i for line in lines.values() for i in line.values()], active_only=False)

    rows = []
    for signal, outcome, market, match, bookmaker in found:
        started = match.kickoff_utc <= now
        clv, closing_at = _clv(signal, outcome.code, market, match, lines[market.id], prices) if started else (None, None)
        both = [p for p in (signal.proportional_probability, signal.power_probability) if p is not None]
        values = sorted(expected_value(p, signal.decimal_odds) for p in both)
        rows.append(
            SignalRow(
                market_outcome_id=outcome.id,
                match_id=match.id,
                home_team=match.home_team.name,
                away_team=match.away_team.name,
                kickoff_utc=match.kickoff_utc,
                market_label=market.label,
                outcome_label=outcome.code,
                bookmaker=bookmaker,
                grade=SignalGrade(signal.grade),
                status=SignalStatus(signal.status) if signal.status else None,
                found_at=signal.found_at,
                read_at=signal.read_at,
                odds=signal.decimal_odds,
                probability=mean(both) if both else None,
                advantage=(values[0], values[-1]) if values else None,
                our_probability=signal.our_probability,
                started=started,
                won=has_won(db, market, outcome.code, match),
                clv=clv,
                closing_at=closing_at,
            )
        )
    return rows


def once_each(rows: list[SignalRow]) -> list[SignalRow]:
    """A price can be in the register with more than one grade, but it is one bet: the first."""
    first: dict[tuple[int, str], SignalRow] = {}
    for row in sorted(rows, key=lambda r: r.found_at):
        first.setdefault((row.market_outcome_id, row.bookmaker), row)
    return list(first.values())


def _lines(db: Session, market_ids: set[int]) -> dict[int, dict[str, int]]:
    """The outcome ids by code, for each market."""
    lines: dict[int, dict[str, int]] = {}
    for outcome in db.scalars(select(MarketOutcome).where(MarketOutcome.market_id.in_(market_ids))):
        lines.setdefault(outcome.market_id, {})[outcome.code] = outcome.id
    return lines


def _clv(
    signal: PriceSignal,
    code: str,
    market: Market,
    match: Match,
    line: dict[str, int],
    prices: dict[int, list[TypedOdds]],
) -> tuple[float | None, datetime | None]:
    """None without two other complete lines read after the signal."""
    later: dict[int, dict[str, TypedOdds]] = {}
    for other_code, outcome_id in line.items():
        for price in prices.get(outcome_id, []):
            is_later = signal.compared_until < price.entered_at <= match.kickoff_utc
            if price.bookmaker_id != signal.bookmaker_id and price.decimal_odds is not None and is_later:
                later.setdefault(price.bookmaker_id, {})[other_code] = price
    codes = market_of(market, match).codes
    sites = [{c: p.decimal_odds for c, p in site.items()} for site in later.values()]
    fair = fair_prices(sites, codes, probabilities_total(market.category))
    if fair is None:
        return None, None
    closing = mean((fair[code].proportional, fair[code].power))
    closing_at = max(p.entered_at for site in later.values() if len(site) == len(codes) for p in site.values())
    return expected_value(closing, signal.decimal_odds), closing_at
