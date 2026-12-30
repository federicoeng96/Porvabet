"""The prices written or imported by the user that are in force."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.decision.markets import MatchMarket
from app.models.bookmaker import Bookmaker, TypedOdds
from app.models.market import Market
from app.models.match import Match


def last_odds(
    db: Session, market_outcome_ids: list[int], active_only: bool = True, by_hand_only: bool = False
) -> dict[int, list[TypedOdds]]:
    """What is in force for each outcome, one row per site: a price, or the note that the
    site doesn't have it. The one read last counts, whatever the order they were saved in.
    Removed prices are left out."""
    query = (
        select(TypedOdds)
        .where(TypedOdds.market_outcome_id.in_(market_outcome_ids))
        .order_by(TypedOdds.entered_at, TypedOdds.id)
    )
    if active_only:
        query = query.join(Bookmaker, Bookmaker.id == TypedOdds.bookmaker_id).where(Bookmaker.active)
    if by_hand_only:
        query = query.where(TypedOdds.import_id.is_(None))
    last = {(row.market_outcome_id, row.bookmaker_id): row for row in db.scalars(query)}
    out: dict[int, list[TypedOdds]] = {}
    for (outcome_id, _), row in sorted(last.items()):
        if row.decimal_odds is not None or not row.offered:
            out.setdefault(outcome_id, []).append(row)
    return out


def market_of(row: Market, match: Match) -> MatchMarket:
    team = {None: None, match.home_team_id: "HOME", match.away_team_id: "AWAY"}[row.team_id]
    return MatchMarket(row.category, row.line, team)
