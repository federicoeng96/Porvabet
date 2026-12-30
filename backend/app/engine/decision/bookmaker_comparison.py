"""What each site usually pays for each kind of bet, learned from the prices typed in
or imported.

A price is compared with our own probability: a site that offers `probability ** -power`
pays the fair odds with power 1, and less the lower the power is. It is the same shape as
`estimated_odds`: like bookmakers do, it takes more off longshots. The typical power of a
site is the median of its prices, so a wrong digit doesn't move it.

Our probability can be wrong, but it is the same for every site: when they are compared on
the same selections the error cancels out. Nothing here touches probabilities or choices.
"""

import math
from collections import defaultdict
from dataclasses import dataclass
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.decision.bookmakers import all_bookmakers
from app.engine.decision.markets import MatchMarket
from app.engine.decision.typed_prices import last_odds
from app.engine.decision.value import MAX_PLAUSIBLE_VALUE, expected_value
from app.models.bookmaker import TypedOdds
from app.models.enums import MarketFamily
from app.models.market import Market, MarketOutcome

MIN_PRICES = 10  # with fewer, nothing is said about a site

TEAM_CORNERS = "TEAM_CORNERS"
EVERYTHING = "ALL"
PRICE_FAMILIES = (
    MarketFamily.RESULT.value,
    MarketFamily.GOALS.value,
    MarketFamily.CORNERS.value,  # only the total of the match
    TEAM_CORNERS,
    MarketFamily.CARDS.value,
    MarketFamily.FOULS.value,
    MarketFamily.SHOTS.value,
    EVERYTHING,
)


def price_family(market: Market) -> str:
    """The families of the site, with the corners of one team on their own: their prices
    can be much lower."""
    family = MatchMarket(market.category).family
    return TEAM_CORNERS if family == MarketFamily.CORNERS and market.team_id is not None else family.value


@dataclass(frozen=True)
class SitePrices:
    bookmaker_id: int
    count: int
    power: float | None  # None = too few prices
    typical_odds: float | None  # what it pays when the fair odds are the ones of the family


@dataclass(frozen=True)
class FamilyComparison:
    family: str
    fair_odds: float | None  # the median ones, to show every site on the same example
    sites: list[SitePrices]
    best: list[int]  # who pays most; more than one when equal, empty when there is nobody to compare


def typical_odds(fair_odds: float, power: float) -> float:
    return max(1.01, round(fair_odds**power, 2))


def compare_bookmakers(db: Session) -> list[FamilyComparison]:
    """One entry per family, over all the prices in force on the active sites."""
    outcome_ids = list(db.scalars(select(TypedOdds.market_outcome_id).distinct()))
    markets = dict(
        db.execute(
            select(MarketOutcome.id, Market)
            .join(Market, Market.id == MarketOutcome.market_id)
            .where(MarketOutcome.id.in_(outcome_ids))
        ).all()
    )
    powers: dict[str, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    fair: dict[str, dict[int, float]] = defaultdict(dict)
    for outcome_id, entries in last_odds(db, outcome_ids).items():
        for entry in entries:
            p, odds = entry.final_probability, entry.decimal_odds
            if odds is None or p is None or expected_value(p, odds) > MAX_PLAUSIBLE_VALUE:
                continue
            for family in (price_family(markets[outcome_id]), EVERYTHING):
                powers[family][entry.bookmaker_id].append(math.log(odds) / -math.log(p))
                fair[family][outcome_id] = 1 / p
    site_ids = [b.id for b in all_bookmakers(db) if b.active]
    return [_family(name, site_ids, powers[name], list(fair[name].values())) for name in PRICE_FAMILIES]


def _family(name: str, site_ids: list[int], powers: dict[int, list[float]], fair: list[float]) -> FamilyComparison:
    fair_odds = round(median(fair), 2) if fair else None
    sites = []
    for site_id in site_ids:
        values = powers.get(site_id, [])
        power = median(values) if len(values) >= MIN_PRICES else None
        sites.append(
            SitePrices(site_id, len(values), power, typical_odds(fair_odds, power) if power is not None else None)
        )
    known = sorted((s for s in sites if s.power is not None), key=lambda s: -s.power)
    best = [s.bookmaker_id for s in known if s.typical_odds == known[0].typical_odds] if len(known) > 1 else []
    return FamilyComparison(name, fair_odds, sites, best)
