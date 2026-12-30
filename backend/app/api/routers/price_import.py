"""Prices of many bookmakers from a pasted text or a file: first a preview, then the save."""

from collections import Counter
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.routers.matches import analyze_batch
from app.engine.decision.price_errors import SignalGrade, check_prices
from app.engine.decision.price_import import (
    COLUMNS,
    MARKET_NAMES,
    PricesRead,
    TextNotReadable,
    read_prices,
    save_prices,
)
from app.engine.decision.signal_register import record_signals
from app.models.bookmaker import PriceImport

router = APIRouter(prefix="/price-import", tags=["price-import"])


class TextIn(BaseModel):
    text: str = Field(max_length=20_000_000)


class RejectedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    line: int
    text: str
    reason: str


class ImportedMatchOut(BaseModel):
    home_team: str
    away_team: str
    kickoff_utc: datetime  # the one Porvabet uses
    is_new: bool  # not in Porvabet: the save creates it
    kickoff_in_text: datetime | None  # only when it is another one
    prices: int
    bookmakers: int


class CountOut(BaseModel):
    name: str
    prices: int


class ImportedBookmakerOut(CountOut):
    active: bool  # False: its prices are kept, but not used until it is turned on


class PreviewOut(BaseModel):
    recognized: int
    to_save: int
    already_there: int  # recognized too: same price, read at the same time
    rejected: list[RejectedOut]
    unknown_bookmakers: list[str]
    matches: list[ImportedMatchOut]
    bookmakers: list[ImportedBookmakerOut]
    markets: list[CountOut]


class SavedOut(PreviewOut):
    analyzed: int  # matches
    not_analyzed: list[str]  # too few past matches: they have prices but no probabilities
    signals: dict[SignalGrade, int]  # prices out of line, on the matches of the text


class PastImportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    imported_at: datetime
    saved: int
    already_there: int
    rejected: int
    new_matches: int


class FormatOut(BaseModel):
    columns: list[str]
    markets: list[str]


@router.get("/format", response_model=FormatOut)
def get_format():
    return FormatOut(columns=list(COLUMNS), markets=list(MARKET_NAMES))


@router.get("", response_model=list[PastImportOut])
def list_imports(db: Session = Depends(get_db)):
    """Latest first."""
    return list(db.scalars(select(PriceImport).order_by(PriceImport.id.desc()).limit(20)))


@router.post("/preview", response_model=PreviewOut)
def preview(payload: TextIn, db: Session = Depends(get_db)):
    return _preview(_read(db, payload.text))


@router.post("", response_model=SavedOut)
def import_prices(payload: TextIn, db: Session = Depends(get_db)):
    """Saves the prices, then brings the analysis of their matches up to date: the new
    matches have none, and the risk level of a selection comes from its best price."""
    read = _read(db, payload.text)
    if not read.to_save:
        raise HTTPException(409, "Non c'è nessuna quota nuova da salvare.")
    shown = _preview(read)
    save_prices(db, read)
    db.commit()

    now = datetime.now(UTC)
    names = {m.match.id: f"{m.home_team} – {m.away_team}" for m in read.matches if m.kickoff_utc > now}
    batch = analyze_batch(db, list(names), refresh_odds=False)
    signals = check_prices(db, match_ids=list(names)).signals
    record_signals(db, signals)
    db.commit()
    found = Counter(signal.grade for signal in signals)
    return SavedOut(
        **shown.model_dump(),
        analyzed=batch.succeeded,
        not_analyzed=[names[r.match_id] for r in batch.results if r.status != "ok"],
        signals={grade: found[grade] for grade in SignalGrade},
    )


def _read(db: Session, text: str) -> PricesRead:
    try:
        return read_prices(db, text)
    except TextNotReadable as exc:
        raise HTTPException(422, str(exc)) from exc


def _preview(read: PricesRead) -> PreviewOut:
    by_match = Counter(row.match for row in read.rows)
    sites = {(row.match, row.bookmaker.id) for row in read.rows}
    by_site = Counter(row.bookmaker for row in read.rows)
    by_market = Counter(row.market.label("casa", "ospite") for row in read.rows)
    return PreviewOut(
        recognized=len(read.rows),
        to_save=len(read.to_save),
        already_there=len(read.rows) - len(read.to_save),
        rejected=[RejectedOut.model_validate(r) for r in read.rejected],
        unknown_bookmakers=read.unknown_bookmakers,
        matches=[
            ImportedMatchOut(
                home_team=m.home_team,
                away_team=m.away_team,
                kickoff_utc=m.kickoff_utc,
                is_new=m.is_new,
                kickoff_in_text=m.kickoff_in_text if m.kickoff_in_text != m.kickoff_utc else None,
                prices=by_match[m],
                bookmakers=sum(match is m for match, _ in sites),
            )
            for m in read.matches
        ],
        bookmakers=[
            ImportedBookmakerOut(name=b.name, prices=n, active=b.active)
            for b, n in sorted(by_site.items(), key=lambda item: item[0].id)
        ],
        markets=[CountOut(name=name, prices=n) for name, n in by_market.most_common()],
    )
