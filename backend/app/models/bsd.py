from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

# Player data under evaluation (app/bsd). Not linked to the site's tables, which never read
# them: these two can be emptied or dropped without consequences.


class BsdEvent(Base):
    """A match as listed by BSD."""

    __tablename__ = "bsd_events"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)  # BSD's own id
    competition: Mapped[str] = mapped_column(String(16))  # "EPL", "SERIE_A"
    season: Mapped[str] = mapped_column(String(16))  # "2024/2025"
    kickoff_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32))
    home_team_id: Mapped[int]
    away_team_id: Mapped[int]
    home_team: Mapped[str] = mapped_column(String(128))
    away_team: Mapped[str] = mapped_column(String(128))
    home_goals: Mapped[int | None]
    away_goals: Mapped[int | None]


class BsdAnswer(Base):
    """What BSD answered about one match, kept as received."""

    __tablename__ = "bsd_answers"

    event_id: Mapped[int] = mapped_column(ForeignKey("bsd_events.id"), primary_key=True)
    # "lineups", "player-stats", "stats", or "lineups-before": the line-ups and absences known
    # before kick-off, the only ones a prediction could have used.
    kind: Mapped[str] = mapped_column(String(16), primary_key=True)
    content: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))  # None = BSD has nothing
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
