from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class EPlay24Odds(Base, TimestampMixin):
    """One ePlay24 price typed in by the user. Rows are only ever added: correcting
    a price adds a new one, and the last before kickoff counts as the simulated bet.

    Kept apart from `OddsQuote` on purpose: a hand-typed price must never reach the
    goals model or a backtest.
    """

    __tablename__ = "eplay24_odds"

    id: Mapped[int] = mapped_column(primary_key=True)
    market_outcome_id: Mapped[int] = mapped_column(ForeignKey("market_outcomes.id"), index=True)
    decimal_odds: Mapped[float | None] = mapped_column(Float, nullable=True)  # None = price removed
    entered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # As shown to the user at that moment: later analyses must not rewrite history.
    final_probability: Mapped[float] = mapped_column(Float)
    market_probability: Mapped[float | None] = mapped_column(Float, nullable=True)  # None = not verified
