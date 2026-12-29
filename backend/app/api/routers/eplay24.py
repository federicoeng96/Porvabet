from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.engine.decision.bet_register import OddsNotAccepted, register, save_odds, summarize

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
    market_label: str
    outcome_label: str
    entered_at: datetime
    odds: float
    probability: float
    value: float | None
    check_odds: bool
    is_bet: bool
    won: bool | None
    clv: float | None


class RegisterSummaryOut(BaseModel):
    count: int
    settled: int
    profit: float
    roi: float | None
    roi_interval: tuple[float, float] | None
    clv: float | None
    clv_interval: tuple[float, float] | None


class RegisterOut(BaseModel):
    rows: list[RegisterRowOut]
    bets: RegisterSummaryOut  # value above zero: the simulated bets
    everything: RegisterSummaryOut  # every price entered, to compare with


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
    return RegisterOut(
        rows=[RegisterRowOut(**vars(r)) for r in rows],
        bets=RegisterSummaryOut(**vars(summarize([r for r in rows if r.is_bet]))),
        everything=RegisterSummaryOut(**vars(summarize([r for r in rows if not r.check_odds]))),
    )
