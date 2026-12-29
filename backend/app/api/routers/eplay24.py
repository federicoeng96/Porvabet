from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.engine.decision.bet_register import (
    OddsNotAccepted,
    RegisterRow,
    register,
    save_odds,
    summarize,
)
from app.models.enums import MarketFamily

router = APIRouter(prefix="/eplay24", tags=["eplay24"])


class OddsIn(BaseModel):
    market_outcome_id: int
    # None removes the price. No single football price is above 1000.
    odds: float | None = Field(gt=1, le=1000)


class OddsOut(BaseModel):
    odds: float | None
    entered_at: datetime


class RegisterRowOut(BaseModel):
    match_id: int
    home_team: str
    away_team: str
    kickoff_utc: datetime
    family: MarketFamily
    market_label: str
    outcome_label: str
    entered_at: datetime
    odds: float
    probability: float
    value: float
    verified: bool
    check_odds: bool
    is_bet: bool
    won: bool | None
    clv: float | None


class RegisterSummaryOut(BaseModel):
    count: int
    settled: int
    predicted: float | None
    observed: float | None
    profit: float
    roi: float | None
    roi_interval: tuple[float, float] | None
    clv: float | None
    clv_interval: tuple[float, float] | None


class FamilySummaryOut(BaseModel):
    family: MarketFamily
    everything: RegisterSummaryOut  # every price entered: do the probabilities come true?
    favourable: RegisterSummaryOut  # value above zero, indicative ones included: does it pay?


class RegisterOut(BaseModel):
    rows: list[RegisterRowOut]
    bets: RegisterSummaryOut  # value above zero: the simulated bets
    everything: RegisterSummaryOut  # every price entered, to compare with
    families: list[FamilySummaryOut]


@router.post("/odds", response_model=OddsOut)
def enter_odds(payload: OddsIn, db: Session = Depends(get_db)):
    try:
        entry = save_odds(db, payload.market_outcome_id, payload.odds)
    except OddsNotAccepted as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return OddsOut(odds=entry.decimal_odds, entered_at=entry.entered_at)


@router.get("/register", response_model=RegisterOut)
def get_register(db: Session = Depends(get_db)):
    rows = register(db)
    good = [r for r in rows if not r.check_odds]
    return RegisterOut(
        rows=[RegisterRowOut(**vars(r)) for r in rows],
        bets=_summary([r for r in rows if r.is_bet]),
        everything=_summary(good),
        families=[
            FamilySummaryOut(
                family=family,
                everything=_summary([r for r in good if r.family == family]),
                favourable=_summary([r for r in good if r.family == family and r.value > 0]),
            )
            for family in MarketFamily
        ],
    )


def _summary(rows: list[RegisterRow]) -> RegisterSummaryOut:
    return RegisterSummaryOut(**vars(summarize(rows)))
