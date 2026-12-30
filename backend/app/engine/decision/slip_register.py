"""Slips saved as simulated bets: make-believe money, kept apart from the single bets.

A slip is frozen when it is saved. Prices and probabilities are copied from what the
page showed, so a new analysis or a new price never touches it; only the
results of its matches are read each time. A slip is played on one site, so all the prices
typed in are of that one; where it has none yet, the typical price is used and marked.
"""

import math
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.engine.decision.bet_register import OddsNotAccepted, has_won, is_played, open_prediction
from app.engine.decision.markets import MatchMarket
from app.engine.decision.risk_level import ESTIMATED
from app.engine.decision.value import EdgeGrade, edge_grade, expected_value
from app.models.bookmaker import Bookmaker
from app.models.enums import MarketFamily
from app.models.market import Market, MarketOutcome
from app.models.match import Match
from app.models.slip import SimulatedSlip, SimulatedSlipLeg


@dataclass(frozen=True)
class ShownLeg:
    """A selection as the user sees it when pressing the button."""

    market_outcome_id: int
    odds: float
    typed: bool  # False = not the site's own price, but the typical one shown in its place
    probability: float


@dataclass(frozen=True)
class SlipLegRow:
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
    verified: bool | None  # False = there was no market average to check it against, None = not known
    played: bool
    won: bool | None  # None = result not known

    @property
    def value(self) -> float:
        return expected_value(self.probability, self.odds)

    @property
    def grade(self) -> EdgeGrade:
        return edge_grade(self.value)


@dataclass(frozen=True)
class SlipRow:
    id: int
    saved_at: datetime
    stake: float
    bookmaker: str | None  # None = all its prices are the typical ones
    legs: list[SlipLegRow]

    @property
    def odds(self) -> float:
        return math.prod(leg.odds for leg in self.legs)

    @property
    def probability(self) -> float:
        """At most one selection per match, so they are independent."""
        return math.prod(leg.probability for leg in self.legs)

    @property
    def value(self) -> float:
        return expected_value(self.probability, self.odds)

    @property
    def won(self) -> bool | None:
        """One lost selection is enough, whatever the others do."""
        results = [leg.won for leg in self.legs]
        if False in results:
            return False
        return None if None in results else True

    @property
    def profit(self) -> float | None:
        if self.won is None:
            return None
        return round(self.stake * self.odds - self.stake, 2) if self.won else -self.stake


def save_slip(
    db: Session, stake: float, bookmaker_id: int | None, legs: list[ShownLeg], now: datetime | None = None
) -> SlipRow:
    now = now or datetime.now(UTC)
    has_prices = any(leg.typed for leg in legs)
    bookmaker = db.get(Bookmaker, bookmaker_id) if bookmaker_id is not None and has_prices else None
    if has_prices and bookmaker is None:
        raise OddsNotAccepted("Il bookmaker della schedina non c'è più: ricarica la pagina.")
    rows, matches = [], set()
    for leg in legs:
        prediction, match = open_prediction(db, leg.market_outcome_id, now)
        if not math.isclose(prediction.probability, leg.probability, rel_tol=1e-9):
            raise OddsNotAccepted("L'analisi è cambiata da quando hai aperto la pagina: ricaricala e riprova.")
        if match.id in matches:
            raise OddsNotAccepted("Una schedina può avere una sola selezione per partita.")
        matches.add(match.id)
        usual = leg.odds == prediction.typical_odds
        rows.append(
            SimulatedSlipLeg(
                market_outcome_id=leg.market_outcome_id,
                odds=leg.odds,
                odds_source=bookmaker.name if leg.typed else prediction.typical_source if usual else ESTIMATED,
                probability=prediction.probability,
                verified=prediction.market_probability is not None,
            )
        )
    slip = SimulatedSlip(
        saved_at=now, stake=round(stake, 2), bookmaker=bookmaker.name if bookmaker else None, legs=rows
    )
    db.add(slip)
    db.flush()
    return _row(db, slip)


def saved_slips(db: Session) -> list[SlipRow]:
    """Latest first."""
    query = select(SimulatedSlip).options(selectinload(SimulatedSlip.legs)).order_by(SimulatedSlip.id.desc())
    return [_row(db, slip) for slip in db.scalars(query)]


def _row(db: Session, slip: SimulatedSlip) -> SlipRow:
    found = db.execute(
        select(MarketOutcome, Market, Match)
        .join(Market, Market.id == MarketOutcome.market_id)
        .join(Match, Match.id == Market.match_id)
        .where(MarketOutcome.id.in_([leg.market_outcome_id for leg in slip.legs]))
    )
    outcomes = {outcome.id: (outcome, market, match) for outcome, market, match in found}
    legs = []
    for leg in slip.legs:
        outcome, market, match = outcomes[leg.market_outcome_id]
        kind = MatchMarket(market.category, market.line)
        legs.append(
            SlipLegRow(
                match_id=match.id,
                home_team=match.home_team.name,
                away_team=match.away_team.name,
                kickoff_utc=match.kickoff_utc,
                family=kind.family,
                market_label=market.label,
                outcome_label=outcome.code,
                odds=leg.odds,
                odds_source=leg.odds_source,
                probability=leg.probability,
                verified=leg.verified,
                played=is_played(match),
                won=has_won(db, market, outcome.code, match),
            )
        )
    return SlipRow(id=slip.id, saved_at=slip.saved_at, stake=slip.stake, bookmaker=slip.bookmaker, legs=legs)
