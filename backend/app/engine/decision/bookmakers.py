"""The betting sites the user compares. Their prices are typed in or imported by hand:
nothing here reads a site."""

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.engine.decision.final_probability import REFERENCE_BOOKMAKER
from app.engine.decision.risk_level import ESTIMATED
from app.models.bookmaker import Bookmaker, TypedOdds

# Already the names of prices that no site offers.
RESERVED = {REFERENCE_BOOKMAKER.casefold(), "media bookmaker", ESTIMATED.casefold()}


class BookmakerNotAccepted(ValueError):
    """Why the list can't be changed that way, ready to be shown."""


def all_bookmakers(db: Session) -> list[Bookmaker]:
    return list(db.scalars(select(Bookmaker).order_by(Bookmaker.id)))


def is_used(db: Session, bookmaker_id: int) -> bool:
    return bool(db.scalar(select(exists().where(TypedOdds.bookmaker_id == bookmaker_id))))


def add_bookmaker(db: Session, name: str) -> Bookmaker:
    name = " ".join(name.split())
    if not name or name.casefold() in RESERVED:
        raise BookmakerNotAccepted("Scrivi il nome del bookmaker.")
    if db.scalar(select(Bookmaker).where(func.lower(Bookmaker.name) == name.lower())):
        raise BookmakerNotAccepted(f"{name} c'è già.")
    bookmaker = Bookmaker(name=name, active=True)
    db.add(bookmaker)
    db.flush()
    return bookmaker


def set_active(db: Session, bookmaker: Bookmaker, active: bool) -> None:
    others = any(b.active for b in all_bookmakers(db) if b.id != bookmaker.id)
    if not active and not others:
        raise BookmakerNotAccepted("Deve restarne acceso almeno uno.")
    bookmaker.active = active
    db.flush()


def remove_bookmaker(db: Session, bookmaker: Bookmaker) -> None:
    """Only one added by mistake: prices already typed in are never lost."""
    if is_used(db, bookmaker.id):
        raise BookmakerNotAccepted(f"{bookmaker.name} ha già delle quote salvate: puoi solo spegnerlo.")
    set_active(db, bookmaker, False)
    db.delete(bookmaker)
    db.flush()
