from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Bookmaker(Base, TimestampMixin):
    """A betting site whose prices the user types in by hand."""

    __tablename__ = "bookmakers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)
    # Turned off: no field on the page, and its prices count only in the register.
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class TypedOdds(Base, TimestampMixin):
    """What the user wrote about one selection on one site. Rows are only ever added:
    correcting a price adds a new one, and the last before kickoff counts.

    Kept apart from `OddsQuote` on purpose: a hand-typed price must never reach the
    goals model or a backtest.
    """

    __tablename__ = "typed_odds"

    id: Mapped[int] = mapped_column(primary_key=True)
    market_outcome_id: Mapped[int] = mapped_column(ForeignKey("market_outcomes.id"), index=True)
    bookmaker_id: Mapped[int] = mapped_column(ForeignKey("bookmakers.id"))
    # None = price removed, or never there when `offered` is false.
    decimal_odds: Mapped[float | None] = mapped_column(Float, nullable=True)
    offered: Mapped[bool] = mapped_column(Boolean, default=True)  # False = the site doesn't have this selection
    entered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # As shown to the user at that moment: later analyses must not rewrite history.
    final_probability: Mapped[float] = mapped_column(Float)
    market_probability: Mapped[float | None] = mapped_column(Float, nullable=True)  # None = not verified
