from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class SimulatedSlip(Base, TimestampMixin):
    """A slip saved as a simulated bet, with make-believe money. Written once and never
    changed: only the results of its matches are read again."""

    __tablename__ = "simulated_slips"

    id: Mapped[int] = mapped_column(primary_key=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    stake: Mapped[float] = mapped_column(Float)
    # The name, so that nothing done later in the settings touches the slip. None = all its
    # prices were the typical ones.
    bookmaker: Mapped[str | None] = mapped_column(String(40), nullable=True)
    legs: Mapped[list["SimulatedSlipLeg"]] = relationship(order_by="SimulatedSlipLeg.id")


class SimulatedSlipLeg(Base, TimestampMixin):
    """One selection, with the numbers shown when the slip was saved."""

    __tablename__ = "simulated_slip_legs"

    id: Mapped[int] = mapped_column(primary_key=True)
    slip_id: Mapped[int] = mapped_column(ForeignKey("simulated_slips.id"), index=True)
    market_outcome_id: Mapped[int] = mapped_column(ForeignKey("market_outcomes.id"))
    odds: Mapped[float] = mapped_column(Float)
    odds_source: Mapped[str] = mapped_column(String(64))  # the slip's site, "Market Average" or "stimata"
    probability: Mapped[float] = mapped_column(Float)
    # Was there a market average to check the probability against? None = not known, only for
    # slips saved before this column existed.
    verified: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
