from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.engine.decision.bookmaker_comparison import MIN_PRICES, compare_bookmakers
from app.engine.decision.bookmakers import (
    BookmakerNotAccepted,
    add_bookmaker,
    all_bookmakers,
    is_used,
    remove_bookmaker,
    set_active,
)
from app.models.bookmaker import Bookmaker

router = APIRouter(prefix="/bookmakers", tags=["bookmakers"])


class BookmakerOut(BaseModel):
    id: int
    name: str
    active: bool
    used: bool  # True: it has prices, so it can't be deleted


class NewBookmaker(BaseModel):
    name: str = Field(max_length=40)


class BookmakerChange(BaseModel):
    active: bool


class SitePricesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    bookmaker_id: int
    count: int
    power: float | None  # its usual odds are fair_odds ** power; None = too few prices
    typical_odds: float | None  # on the fair odds of the family


class FamilyComparisonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    family: str  # as in SelectionOut.price_family, or "ALL"
    fair_odds: float | None
    sites: list[SitePricesOut]  # only the active ones
    best: list[int]  # empty = too few prices to say


class ComparisonOut(BaseModel):
    min_prices: int
    families: list[FamilyComparisonOut]


@router.get("/comparison", response_model=ComparisonOut)
def get_comparison(db: Session = Depends(get_db)):
    return ComparisonOut(min_prices=MIN_PRICES, families=compare_bookmakers(db))


@router.get("", response_model=list[BookmakerOut])
def list_bookmakers(db: Session = Depends(get_db)):
    return [_out(db, bookmaker) for bookmaker in all_bookmakers(db)]


@router.post("", response_model=BookmakerOut)
def new_bookmaker(payload: NewBookmaker, db: Session = Depends(get_db)):
    try:
        bookmaker = add_bookmaker(db, payload.name)
    except BookmakerNotAccepted as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return _out(db, bookmaker)


@router.patch("/{bookmaker_id}", response_model=BookmakerOut)
def change_bookmaker(bookmaker_id: int, payload: BookmakerChange, db: Session = Depends(get_db)):
    bookmaker = _found(db, bookmaker_id)
    try:
        set_active(db, bookmaker, payload.active)
    except BookmakerNotAccepted as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return _out(db, bookmaker)


@router.delete("/{bookmaker_id}", status_code=204)
def delete_bookmaker(bookmaker_id: int, db: Session = Depends(get_db)):
    try:
        remove_bookmaker(db, _found(db, bookmaker_id))
    except BookmakerNotAccepted as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()


def _found(db: Session, bookmaker_id: int) -> Bookmaker:
    bookmaker = db.get(Bookmaker, bookmaker_id)
    if bookmaker is None:
        raise HTTPException(404, "Bookmaker non trovato.")
    return bookmaker


def _out(db: Session, bookmaker: Bookmaker) -> BookmakerOut:
    return BookmakerOut(
        id=bookmaker.id, name=bookmaker.name, active=bookmaker.active, used=is_used(db, bookmaker.id)
    )
