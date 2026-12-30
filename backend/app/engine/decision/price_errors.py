"""Prices out of line with the other bookmakers, on the upcoming matches.

Each price is compared with the fair one according to the *other* sites: the average of
their probabilities once the margin is taken off. The margin can be removed in two ways and
nobody knows which is right, so both are used and the advantage is a range:

- proportional: the same share off every outcome;
- power: more off longshots, as bookmakers usually do.

A price is reported only when both agree. Our own model takes no part in this: the page
shows next to each price whether it agrees.
"""

import enum
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from statistics import mean

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.engine.decision.typed_prices import last_odds, market_of
from app.engine.decision.value import expected_value
from app.engine.statistical.market_ratings import remove_margin
from app.models.bookmaker import TypedOdds
from app.models.enums import MarketCategory, MatchStatus
from app.models.market import Market, MarketOutcome
from app.models.match import Match

MIN_BOOKMAKERS = 3  # on the same line, the one being judged included
ERROR_ABOVE = 0.05
OUT_OF_GROUP_FROM = 0.08


class SignalGrade(enum.StrEnum):
    ERROR = "ERROR"  # "Possibile errore": more than 5% with both methods
    INTERESTING = "INTERESTING"  # more than zero with both
    OUT_OF_GROUP = "OUT_OF_GROUP"  # at least 8% above the average of the others, and no more


@dataclass(frozen=True)
class FairPrice:
    """The probability of one outcome according to several bookmakers."""

    proportional: float
    power: float

    def advantage(self, odds: float) -> tuple[float, float]:
        """Lowest and highest of the two."""
        low, high = sorted(expected_value(p, odds) for p in (self.proportional, self.power))
        return low, high


SitePrices = Mapping[str, float]  # odds by outcome code
FairLine = dict[str, FairPrice]  # by outcome code


def without_margin(odds: SitePrices, codes: tuple[str, ...], total: float) -> FairLine | None:
    """The probabilities of one site. None if an outcome is missing: the margin can only be
    taken off a line with all of them."""
    if any(code not in odds for code in codes):
        return None
    implied = [1 / odds[code] for code in codes]
    power = remove_margin([odds[code] for code in codes], total)
    return {
        code: FairPrice(p * total / sum(implied), float(q)) for code, p, q in zip(codes, implied, power, strict=True)
    }


def average(lines: list[FairLine]) -> FairLine:
    return {
        code: FairPrice(mean(line[code].proportional for line in lines), mean(line[code].power for line in lines))
        for code in lines[0]
    }


def fair_prices(sites: list[SitePrices], codes: tuple[str, ...], total: float) -> FairLine | None:
    """None with fewer than two complete lines: one bookmaker alone is not an average."""
    complete = [line for odds in sites if (line := without_margin(odds, codes, total))]
    return average(complete) if len(complete) >= MIN_BOOKMAKERS - 1 else None


def probabilities_total(category: MarketCategory) -> float:
    return 2.0 if category == MarketCategory.DOUBLE_CHANCE else 1.0


def grade_of(advantage: tuple[float, float] | None, above_average: float) -> SignalGrade | None:
    low = round(advantage[0], 9) if advantage else -1.0  # removes only the noise of binary fractions
    if low > ERROR_ABOVE:
        return SignalGrade.ERROR
    if low > 0:
        return SignalGrade.INTERESTING
    return SignalGrade.OUT_OF_GROUP if is_out_of_group(above_average) else None


def is_out_of_group(above_average: float) -> bool:
    return round(above_average, 9) >= OUT_OF_GROUP_FROM


@dataclass(frozen=True)
class FoundSignal:
    match: Match
    market: Market
    outcome: MarketOutcome
    price: TypedOdds
    others: list[TypedOdds]  # the same selection on the other sites
    incomplete: list[int]  # the ones of `others` without all the outcomes: not in the fair price
    above_average: float  # of the prices of the others, margin included
    fair: FairPrice | None  # None = too few complete lines
    grade: SignalGrade
    compared_until: datetime  # when the last of the prices compared was read

    @property
    def advantage(self) -> tuple[float, float] | None:
        return self.fair.advantage(self.price.decimal_odds) if self.fair else None


@dataclass(frozen=True)
class Check:
    signals: list[FoundSignal]  # the best ones first
    prices: int  # how many could be compared
    skipped: int  # prices on lines with fewer than three bookmakers


def check_prices(db: Session, now: datetime | None = None, match_ids: list[int] | None = None) -> Check:
    """All the prices in force on the matches not started yet."""
    query = (
        select(MarketOutcome, Market, Match)
        .join(Market, Market.id == MarketOutcome.market_id)
        .join(Match, Match.id == Market.match_id)
        .options(joinedload(Match.home_team), joinedload(Match.away_team))
        .where(
            Match.status != MatchStatus.FINISHED,
            Match.kickoff_utc > (now or datetime.now(UTC)),
            MarketOutcome.id.in_(select(TypedOdds.market_outcome_id)),
        )
        .order_by(MarketOutcome.id)
    )
    if match_ids is not None:
        query = query.where(Match.id.in_(match_ids))
    lines: dict[int, list[tuple[MarketOutcome, Market, Match]]] = {}
    for outcome, market, match in db.execute(query):
        lines.setdefault(market.id, []).append((outcome, market, match))
    in_force = last_odds(db, [outcome.id for line in lines.values() for outcome, _, _ in line])

    signals, counts = [], Counter()
    for line in lines.values():
        prices = {
            outcome.id: {p.bookmaker_id: p for p in in_force.get(outcome.id, []) if p.decimal_odds is not None}
            for outcome, _, _ in line
        }
        for row in line:
            compared = len(prices[row[0].id]) >= MIN_BOOKMAKERS
            counts[compared] += len(prices[row[0].id])
        signals += _signals_of_line(line, prices)
    order = list(SignalGrade)
    signals.sort(key=lambda s: (order.index(s.grade), -(s.advantage or (-1.0, 0.0))[0]))
    return Check(signals, counts[True], counts[False])


def _signals_of_line(
    line: list[tuple[MarketOutcome, Market, Match]], prices: dict[int, dict[int, TypedOdds]]
) -> list[FoundSignal]:
    _, market, match = line[0]
    codes = market_of(market, match).codes
    by_site: dict[int, dict[str, float]] = {}
    for outcome, _, _ in line:
        for site, price in prices[outcome.id].items():
            by_site.setdefault(site, {})[outcome.code] = price.decimal_odds
    compared_until = max((p.entered_at for sites in prices.values() for p in sites.values()), default=None)
    total = probabilities_total(market.category)
    # What the others think is fair, for each site being judged.
    fair = {
        site: fair_prices([odds for other, odds in by_site.items() if other != site], codes, total)
        for site in by_site
    }

    found = []
    for outcome, _, _ in line:
        sites = prices[outcome.id]
        if len(sites) < MIN_BOOKMAKERS:
            continue
        for site, price in sites.items():
            others = [p for other, p in sites.items() if other != site]
            above_average = price.decimal_odds / mean(p.decimal_odds for p in others) - 1
            fair_price = fair[site][outcome.code] if fair[site] else None
            grade = grade_of(fair_price and fair_price.advantage(price.decimal_odds), above_average)
            if grade is None:
                continue
            found.append(
                FoundSignal(
                    match=match,
                    market=market,
                    outcome=outcome,
                    price=price,
                    others=others,
                    incomplete=[p.bookmaker_id for p in others if len(by_site[p.bookmaker_id]) < len(codes)],
                    above_average=above_average,
                    fair=fair_price,
                    grade=grade,
                    compared_until=compared_until,
                )
            )
    return found
