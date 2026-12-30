"""What the other bookmakers say about a price.

An advantage that only our model sees is not one: on 30/12/2026 Coventry – Brentford under
11.5 corners at 1.37 was green because the model said 75%, while the line of another site
said 65-67%. So the advantage of a price is computed on the market whenever there is one:

- the lines of at least two *other* sites, without margin. Of the two ways to take it off
  the lower probability counts, so there is an advantage only when both see it, as on the
  page "Errori di quota";
- otherwise the average odds of football-data.co.uk (`market_probability`);
- otherwise nothing: the model is alone and its advantage is never green.

The model's own probability is compared with the market too, and here the line of a single
site is enough: it doesn't confirm a price, but it can say that the model is far off.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.decision.price_errors import FairPrice, average, probabilities_total, without_margin
from app.engine.decision.typed_prices import last_odds, market_of
from app.models.bookmaker import Bookmaker, TypedOdds
from app.models.market import Market, MarketOutcome
from app.models.match import Match

MIN_OTHERS = 2
MAX_DISTANCE = 0.05  # between model and market


@dataclass(frozen=True)
class SiteCheck:
    probability: float  # the lower of the two methods
    others: int  # how many sites it comes from


@dataclass(frozen=True)
class OutcomeCheck:
    """`by_site` has the probability to judge a price of each site with, from the others
    only. The key None is for a price of no site in particular: everybody's."""

    by_site: dict[int | None, SiteCheck] = field(default_factory=dict)
    line: FairPrice | None = None  # every complete line, even just one
    sites: int = 0

    def probability(self, site: int | None, average_odds: float | None) -> float | None:
        """The market's, for a price of this site. None = only the model has one."""
        check = self.by_site.get(site)
        return check.probability if check else average_odds

    def market(self, average_odds: float | None) -> float | None:
        """What the market thinks of the selection, to compare the model with."""
        if self.line is None or (self.sites < MIN_OTHERS and average_odds is not None):
            return average_odds
        return (self.line.proportional + self.line.power) / 2

    def is_far(self, model: float | None, average_odds: float | None) -> bool:
        market = self.market(average_odds)
        if model is None or market is None:
            return False
        return round(abs(model - market), 9) > MAX_DISTANCE


NOTHING = OutcomeCheck()


def check_outcomes(db: Session, outcome_ids: Iterable[int], active_only: bool = True) -> dict[int, OutcomeCheck]:
    """For the given selections whose line has at least one complete price list."""
    wanted = set(outcome_ids)
    market_ids = select(MarketOutcome.market_id).where(MarketOutcome.id.in_(wanted))
    rows = db.execute(
        select(MarketOutcome, Market, Match)
        .join(Market, Market.id == MarketOutcome.market_id)
        .join(Match, Match.id == Market.match_id)
        .where(Market.id.in_(market_ids), MarketOutcome.id.in_(select(TypedOdds.market_outcome_id)))
    ).all()
    lines: dict[int, list[tuple[MarketOutcome, Market, Match]]] = {}
    for outcome, market, match in rows:
        lines.setdefault(market.id, []).append((outcome, market, match))
    in_force = last_odds(db, [outcome.id for outcome, _, _ in rows], active_only=active_only)
    sites = [b.id for b in db.scalars(select(Bookmaker)) if b.active or not active_only]

    checks = {}
    for line in lines.values():
        _, market, match = line[0]
        codes, total = market_of(market, match).codes, probabilities_total(market.category)
        prices: dict[int, dict[str, float]] = {}
        for outcome, _, _ in line:
            for price in in_force.get(outcome.id, []):
                if price.decimal_odds is not None:
                    prices.setdefault(price.bookmaker_id, {})[outcome.code] = price.decimal_odds
        fair = {site: p for site, odds in prices.items() if (p := without_margin(odds, codes, total))}
        if not fair:
            continue
        everybody = average(list(fair.values()))
        by_site = {
            site: (average(others), len(others))
            for site in (None, *sites)
            if len(others := [p for other, p in fair.items() if other != site]) >= MIN_OTHERS
        }
        for outcome, _, _ in line:
            if outcome.id in wanted:
                checks[outcome.id] = OutcomeCheck(
                    by_site={
                        site: SiteCheck(min(p[outcome.code].proportional, p[outcome.code].power), n)
                        for site, (p, n) in by_site.items()
                    },
                    line=everybody[outcome.code],
                    sites=len(fair),
                )
    return checks
