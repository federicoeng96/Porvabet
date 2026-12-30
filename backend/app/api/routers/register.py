from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.market_view import market_view
from app.engine.decision.bet_register import (
    OddsNotAccepted,
    RegisterRow,
    register,
    same_line,
    save_odds,
    summarize,
)
from app.engine.decision.market_check import NOTHING, check_outcomes
from app.engine.decision.price_errors import SignalGrade
from app.engine.decision.signal_register import (
    SignalRow,
    SignalStatus,
    once_each,
    signal_register,
)
from app.engine.decision.slip_register import ShownLeg, save_slip, saved_slips
from app.engine.decision.value import EdgeGrade
from app.models.enums import MarketFamily
from app.schemas.analysis import MarketViewOut

router = APIRouter(prefix="/register", tags=["register"])


class OddsIn(BaseModel):
    market_outcome_id: int
    bookmaker_id: int
    # None removes the price. No single football price is above 1000.
    odds: float | None = Field(gt=1, le=1000)
    offered: bool = True  # False: the site doesn't have this selection


class OddsOut(BaseModel):
    odds: float | None
    offered: bool
    entered_at: datetime
    # The market of every selection of the same line, which this price may have changed.
    line: dict[int, MarketViewOut]


class RegisterRowOut(BaseModel):
    match_id: int
    home_team: str
    away_team: str
    kickoff_utc: datetime
    family: MarketFamily
    market_label: str
    outcome_label: str
    entered_at: datetime
    bookmaker: str  # the one that paid best
    odds: float
    probability: float
    value: float
    grade: EdgeGrade
    verified: bool
    check_odds: bool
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
    everything: RegisterSummaryOut  # do the probabilities come true?
    with_advantage: RegisterSummaryOut  # do the good prices pay? Seen by the market or by the model only


class RegisterOut(BaseModel):
    rows: list[RegisterRowOut]
    grades: dict[EdgeGrade, RegisterSummaryOut]
    everything: RegisterSummaryOut  # all but the prices to check, like every other total
    families: list[FamilySummaryOut]


class SignalRowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    match_id: int
    home_team: str
    away_team: str
    kickoff_utc: datetime
    market_label: str
    outcome_label: str
    bookmaker: str
    grade: SignalGrade
    status: SignalStatus | None  # None = never checked on the site
    found_at: datetime
    read_at: datetime
    odds: float
    advantage: tuple[float, float] | None  # None = could not be computed
    our_probability: float | None
    started: bool
    won: bool | None
    clv: float | None  # known only from kickoff on
    closing_at: datetime | None


class SignalRegisterOut(BaseModel):
    rows: list[SignalRowOut]
    # The ones that were gone could not be played: they are counted on their own.
    grades: dict[SignalGrade, RegisterSummaryOut]
    everything: RegisterSummaryOut  # each price once, even with two grades
    confirmed: RegisterSummaryOut
    gone: RegisterSummaryOut


class SlipLegIn(BaseModel):
    """What the page shows: the slip is saved with exactly these numbers, or not at all."""

    market_outcome_id: int
    odds: float = Field(gt=1, le=1000)
    typed: bool  # False: the typical price stands in for the one of the site
    probability: float


class SlipIn(BaseModel):
    stake: float = Field(ge=0.01, le=100_000)  # make-believe money
    bookmaker_id: int | None  # the one site the slip is played on
    legs: list[SlipLegIn] = Field(min_length=1, max_length=50)


class SlipLegOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    match_id: int
    home_team: str
    away_team: str
    kickoff_utc: datetime
    family: MarketFamily
    market_label: str
    outcome_label: str
    odds: float
    odds_source: str
    probability: float
    value: float
    grade: EdgeGrade
    verified: bool | None  # None = not known
    played: bool
    won: bool | None


class SlipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    saved_at: datetime
    stake: float
    bookmaker: str | None  # None = all its prices are the typical ones
    odds: float
    probability: float
    value: float
    legs: list[SlipLegOut]
    won: bool | None  # None = waiting for results
    profit: float | None


class SlipsOut(BaseModel):
    slips: list[SlipOut]
    settled: int
    staked: float  # on the settled ones
    profit: float


@router.post("/odds", response_model=OddsOut)
def enter_odds(payload: OddsIn, db: Session = Depends(get_db)):
    try:
        entry = save_odds(db, payload.market_outcome_id, payload.bookmaker_id, payload.odds, payload.offered)
    except OddsNotAccepted as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    line = same_line(db, payload.market_outcome_id)
    checks = check_outcomes(db, line)
    return OddsOut(
        odds=entry.decimal_odds,
        offered=entry.offered,
        entered_at=entry.entered_at,
        line={outcome_id: market_view(p, checks.get(outcome_id, NOTHING)) for outcome_id, p in line.items()},
    )


@router.get("", response_model=RegisterOut)
def get_register(db: Session = Depends(get_db)):
    rows = register(db)
    good = [r for r in rows if not r.check_odds]
    return RegisterOut(
        rows=[RegisterRowOut(**vars(r)) for r in rows],
        grades={grade: _summary([r for r in good if r.grade == grade]) for grade in EdgeGrade},
        everything=_summary(good),
        families=[
            FamilySummaryOut(
                family=family,
                everything=_summary([r for r in good if r.family == family]),
                with_advantage=_summary(
                    [r for r in good if r.family == family and r.grade in (EdgeGrade.GREEN, EdgeGrade.MODEL)]
                ),
            )
            for family in MarketFamily
        ],
    )


@router.get("/signals", response_model=SignalRegisterOut)
def get_signals(db: Session = Depends(get_db)):
    rows = signal_register(db)
    playable = [r for r in rows if r.status != SignalStatus.GONE]
    return SignalRegisterOut(
        rows=[SignalRowOut.model_validate(r) for r in rows],
        grades={grade: _summary([r for r in playable if r.grade == grade]) for grade in SignalGrade},
        everything=_summary(once_each(playable)),
        confirmed=_summary(once_each([r for r in rows if r.status == SignalStatus.CONFIRMED])),
        gone=_summary(once_each([r for r in rows if r.status == SignalStatus.GONE])),
    )


@router.post("/slips", response_model=SlipOut)
def enter_slip(payload: SlipIn, db: Session = Depends(get_db)):
    try:
        slip = save_slip(db, payload.stake, payload.bookmaker_id, [ShownLeg(**vars(leg)) for leg in payload.legs])
    except OddsNotAccepted as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return slip


@router.get("/slips", response_model=SlipsOut)
def get_slips(db: Session = Depends(get_db)):
    slips = saved_slips(db)
    settled = [s for s in slips if s.won is not None]
    return SlipsOut(
        slips=slips,
        settled=len(settled),
        staked=round(sum(s.stake for s in settled), 2),
        profit=round(sum(s.profit for s in settled), 2),
    )


def _summary(rows: list[RegisterRow] | list[SignalRow]) -> RegisterSummaryOut:
    return RegisterSummaryOut(**vars(summarize(rows)))
