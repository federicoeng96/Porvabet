from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Bookmaker(Base, TimestampMixin):
    """A betting site whose prices the user types in or imports."""

    __tablename__ = "bookmakers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)
    # Turned off: no field on the page, and its prices count only in the register.
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class PriceImport(Base, TimestampMixin):
    """One file or pasted text of prices, already read by somebody on the sites."""

    __tablename__ = "price_imports"

    id: Mapped[int] = mapped_column(primary_key=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    saved: Mapped[int] = mapped_column(Integer)
    already_there: Mapped[int] = mapped_column(Integer)
    rejected: Mapped[int] = mapped_column(Integer)
    new_matches: Mapped[int] = mapped_column(Integer)


class TypedOdds(Base, TimestampMixin):
    """What the user wrote or imported about one selection on one site. Rows are only ever
    added: a new price is a new row, and the one read last before kickoff counts.

    Kept apart from `OddsQuote` on purpose: these prices must never reach the goals model
    or a backtest.
    """

    __tablename__ = "typed_odds"

    id: Mapped[int] = mapped_column(primary_key=True)
    market_outcome_id: Mapped[int] = mapped_column(ForeignKey("market_outcomes.id"), index=True)
    bookmaker_id: Mapped[int] = mapped_column(ForeignKey("bookmakers.id"))
    # None = price removed, or never there when `offered` is false.
    decimal_odds: Mapped[float | None] = mapped_column(Float, nullable=True)
    offered: Mapped[bool] = mapped_column(Boolean, default=True)  # False = the site doesn't have this selection
    # When it was read on the site: for a price typed in, the moment it was saved.
    entered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # None = typed in by hand.
    import_id: Mapped[int | None] = mapped_column(ForeignKey("price_imports.id"), nullable=True)
    # As shown to the user at that moment: later analyses must not rewrite history. None only
    # for an imported price without an analysis yet (the first one fills it in), or on a
    # market the engine doesn't price.
    final_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    market_probability: Mapped[float | None] = mapped_column(Float, nullable=True)  # None = not verified


class PriceSignal(Base, TimestampMixin):
    """A price found out of line with the other bookmakers, as it was at that moment: a
    simulated bet of the register."""

    __tablename__ = "price_signals"

    id: Mapped[int] = mapped_column(primary_key=True)
    market_outcome_id: Mapped[int] = mapped_column(ForeignKey("market_outcomes.id"), index=True)
    bookmaker_id: Mapped[int] = mapped_column(ForeignKey("bookmakers.id"))
    grade: Mapped[str] = mapped_column(String(20))  # SignalGrade
    found_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The latest reading of the prices compared, this one included: a closing price must be
    # read after it, or the signal would be checked against itself.
    compared_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decimal_odds: Mapped[float] = mapped_column(Float)
    above_average: Mapped[float] = mapped_column(Float)
    # According to the other bookmakers. None = too few complete lines.
    proportional_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    power_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    our_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str | None] = mapped_column(String(20), nullable=True)  # SignalStatus; None = never checked
