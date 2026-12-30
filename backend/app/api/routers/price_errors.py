"""The page "Errori di quota": prices out of line with the other bookmakers."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.engine.decision.bet_register import OddsNotAccepted
from app.engine.decision.bookmakers import all_bookmakers
from app.engine.decision.price_errors import (
    MIN_BOOKMAKERS,
    PriceSignal,
    SignalGrade,
    check_prices,
    is_out_of_group,
    record_check,
)
from app.models.prediction import AnalysisVersion, Prediction

router = APIRouter(prefix="/price-errors", tags=["price-errors"])


class OtherPriceOut(BaseModel):
    bookmaker: str
    odds: float
    read_at: datetime
    complete: bool  # False: it doesn't have every outcome, so it is not in the fair price


class SignalOut(BaseModel):
    match_id: int
    home_team: str
    away_team: str
    kickoff_utc: datetime
    market_outcome_id: int
    market_label: str
    outcome_label: str
    bookmaker_id: int
    bookmaker: str
    odds: float
    read_at: datetime
    grade: SignalGrade
    out_of_group: bool
    above_average: float
    fair_odds: tuple[float, float] | None  # lowest and highest of the two methods
    advantage: tuple[float, float] | None
    others: list[OtherPriceOut]
    our_probability: float | None  # None: the model doesn't price it


class SignalsOut(BaseModel):
    signals: list[SignalOut]
    prices: int  # compared
    skipped: int  # on lines with too few bookmakers
    min_bookmakers: int


class CheckIn(BaseModel):
    market_outcome_id: int
    bookmaker_id: int
    still_there: bool


class CheckOut(BaseModel):
    read_at: datetime


@router.get("", response_model=SignalsOut)
def get_signals(db: Session = Depends(get_db)):
    check = check_prices(db)
    names = {b.id: b.name for b in all_bookmakers(db)}
    ours = _our_probabilities(db, [s.outcome.id for s in check.signals])
    return SignalsOut(
        signals=[_out(s, names, ours) for s in check.signals],
        prices=check.prices,
        skipped=check.skipped,
        min_bookmakers=MIN_BOOKMAKERS,
    )


@router.post("/check", response_model=CheckOut)
def check_on_the_site(payload: CheckIn, db: Session = Depends(get_db)):
    try:
        entry = record_check(db, payload.market_outcome_id, payload.bookmaker_id, payload.still_there)
    except OddsNotAccepted as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return CheckOut(read_at=entry.entered_at)


def _our_probabilities(db: Session, outcome_ids: list[int]) -> dict[int, float]:
    rows = db.execute(
        select(Prediction.market_outcome_id, Prediction.probability)
        .join(AnalysisVersion, AnalysisVersion.id == Prediction.analysis_version_id)
        .where(AnalysisVersion.is_current, Prediction.market_outcome_id.in_(outcome_ids))
    )
    return dict(rows.tuples().all())


def _out(signal: PriceSignal, names: dict[int, str], ours: dict[int, float]) -> SignalOut:
    price, fair = signal.price, signal.fair
    return SignalOut(
        match_id=signal.match.id,
        home_team=signal.match.home_team.name,
        away_team=signal.match.away_team.name,
        kickoff_utc=signal.match.kickoff_utc,
        market_outcome_id=signal.outcome.id,
        market_label=signal.market.label,
        outcome_label=signal.outcome.code,
        bookmaker_id=price.bookmaker_id,
        bookmaker=names[price.bookmaker_id],
        odds=price.decimal_odds,
        read_at=price.entered_at,
        grade=signal.grade,
        out_of_group=is_out_of_group(signal.above_average),
        above_average=signal.above_average,
        fair_odds=tuple(sorted((1 / fair.proportional, 1 / fair.power))) if fair else None,
        advantage=signal.advantage,
        others=[
            OtherPriceOut(
                bookmaker=names[p.bookmaker_id],
                odds=p.decimal_odds,
                read_at=p.entered_at,
                complete=p.bookmaker_id not in signal.incomplete,
            )
            for p in sorted(signal.others, key=lambda p: -p.decimal_odds)
        ],
        our_probability=ours.get(signal.outcome.id),
    )
