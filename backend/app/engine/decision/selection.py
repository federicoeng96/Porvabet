"""For each risk level, the best selection whose odds fall in that level's band, plus
up to two alternatives from the same band. An empty band stays empty.

Every level is filled seven times: choosing among all the families of markets, with the
main selection and the alternatives from different ones, and inside each family.

Which one is best? A real value, when there is one. But nearly all the prices are
estimated from the probability itself, so every selection of a band is worth the same;
then the choice is the one that most sets this match apart from the others of its
league (`Candidate.unusual`).
"""

import enum
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
from scipy.special import ndtr

from app.config import settings
from app.engine.decision.final_probability import REFERENCE_BOOKMAKER
from app.engine.decision.markets import BETS_IN_FAMILY, MATCH_RESULT, MatchMarket, Outcome
from app.engine.decision.risk_level import ESTIMATED, estimated_odds, risk_level
from app.engine.decision.value import MAX_PLAUSIBLE_VALUE, expected_value
from app.models.enums import MarketCategory, MarketFamily

# Average gap between the final probabilities and what happened, by market, in
# 2017/18-2024/25 (`scripts/risk_level_report.py`). A value smaller than this is noise.
TYPICAL_ERROR = {
    MarketCategory.MATCH_RESULT: 0.008,
    MarketCategory.DOUBLE_CHANCE: 0.008,
    MarketCategory.TOTAL_GOALS: 0.003,
    MarketCategory.BOTH_TEAMS_TO_SCORE: 0.014,
    MarketCategory.TEAM_GOALS: 0.010,
}
MAX_ALTERNATIVES = 2
RECENT_DAYS = 300
# Below this the model's error is as large as the probability.
MIN_PROBABILITY = 0.03


@dataclass(frozen=True)
class Usual:
    """How likely an outcome is in the matches of its league: average and spread."""

    mean: float
    spread: float

    @classmethod
    def among(cls, probabilities: np.ndarray) -> "Usual":
        return cls(float(probabilities.mean()), float(probabilities.std()))


def pairings(played: Sequence[tuple[date, str, str]]) -> tuple[list[str], list[str]]:
    """Every home-away pair of the teams of a league in the last months it was played:
    the matches one of them is compared with."""
    recent = max(day for day, *_ in played) - timedelta(days=RECENT_DAYS) if played else None
    teams = sorted({team for day, *names in played if day >= recent for team in names})
    pairs = [(home, away) for home in teams for away in teams if home != away]
    return [home for home, _ in pairs], [away for _, away in pairs]


class Reason(enum.StrEnum):
    """Why a selection was chosen."""

    VALUE = "VALUE"  # a real price that pays more than it should
    UNUSUAL = "UNUSUAL"  # more likely than usual in its league: it may not be worth playing
    ORDINARY = "ORDINARY"  # neither: the best there was in the band


def credible_return(category: MarketCategory, probability: float, odds: float) -> float:
    """Expected return if the probability were wrong by as much as it usually is; zero
    when nothing is left."""
    return max(0.0, expected_value(probability - TYPICAL_ERROR[category], odds))


def reason_for(
    category: MarketCategory, probability: float, usual: float | None, odds: float, value: float | None
) -> Reason:
    """`usual` is the average probability in the league, `value` is None without a real
    price: the same numbers `Candidate.preference` decides with."""
    if value is not None and value <= MAX_PLAUSIBLE_VALUE and credible_return(category, probability, odds) > 0:
        return Reason.VALUE
    return Reason.UNUSUAL if usual is not None and probability > usual else Reason.ORDINARY


@dataclass(frozen=True)
class Candidate:
    market: MatchMarket
    code: str
    probability: float  # final
    odds: float
    odds_source: str  # the site of a typed price, REFERENCE_BOOKMAKER or ESTIMATED
    verified: bool = True  # False: no market reference, so no value
    usual: Usual = Usual(0.5, 0.1)
    typical_odds: float = 1.0  # what a bookmaker with the typical margin would offer

    @property
    def value(self) -> float | None:
        """None when there is nothing real to compute it from: an estimated price
        comes from the probability itself."""
        if not self.verified or self.odds_source == ESTIMATED:
            return None
        return expected_value(self.probability, self.odds)

    @property
    def suspicious(self) -> bool:
        return self.value is not None and self.value > MAX_PLAUSIBLE_VALUE

    @property
    def unusual(self) -> float:
        """How much more likely than usual in its league this outcome is, up to 1; zero
        or less when it is not. It is the chance that the best of all the bets of the
        family would stand out less than this one in an ordinary match: without counting
        the bets, the families with more of them would nearly always win."""
        steps = (self.probability - self.usual.mean) / max(self.usual.spread, 0.01)
        return float(2 * ndtr(steps) - 1) ** BETS_IN_FAMILY[self.market.family] if steps > 0 else steps

    @property
    def preference(self) -> tuple:
        """Lowest first."""
        real_value = 0.0
        if self.value is not None:
            real_value = credible_return(self.market.category, self.probability, self.odds)
        typed = self.odds_source not in (REFERENCE_BOOKMAKER, ESTIMATED)
        pays_little = typed and self.odds < self.typical_odds
        return self.suspicious, -real_value, pays_little, -self.unusual

    @property
    def bet(self) -> tuple:
        """Two selections with the same one are the same bet at different prices."""
        return *self.market.bet, self.code if self.market.family == MarketFamily.RESULT else None


@dataclass(frozen=True)
class RiskLevelSelection:
    risk_level: int
    main: Candidate | None  # None: no selection has odds in this band
    alternatives: tuple[Candidate, ...] = ()

    @property
    def picks(self) -> tuple[Candidate, ...]:
        return (self.main, *self.alternatives) if self.main else ()


def build_candidates(
    probabilities: Mapping[Outcome, float],
    average_odds: Mapping[Outcome, float],
    typed_odds: Mapping[Outcome, tuple[float, str]],  # with the name of the site
    verified: Mapping[Outcome, bool],
    usual: Mapping[Outcome, Usual],
) -> list[Candidate]:
    estimates = _estimates(probabilities)
    candidates = []
    for (market, code), probability in probabilities.items():
        if (market, code) in typed_odds:
            odds, source = typed_odds[market, code]
        elif (market, code) in average_odds:
            odds, source = average_odds[market, code], REFERENCE_BOOKMAKER
        else:
            odds, source = estimates[market, code], ESTIMATED
        candidates.append(
            Candidate(
                market,
                code,
                probability,
                odds,
                source,
                verified[market, code],
                usual[market, code],
                estimates[market, code],
            )
        )
    return candidates


def _estimates(probabilities: Mapping[Outcome, float]) -> dict[Outcome, float]:
    # Each outcome against its opposite, except 1X2 where the margin is on three.
    p = np.array(list(probabilities.values()))
    estimates = dict(zip(probabilities, estimated_odds(np.stack([p, 1 - p], axis=1))[:, 0], strict=True))
    three_way = estimated_odds(np.array([probabilities[MATCH_RESULT, code] for code in MATCH_RESULT.codes]))
    estimates.update({(MATCH_RESULT, code): odds for code, odds in zip(MATCH_RESULT.codes, three_way, strict=True)})
    return {outcome: float(odds) for outcome, odds in estimates.items()}


def build_risk_ladders(candidates: list[Candidate]) -> dict[MarketFamily | None, list[RiskLevelSelection]]:
    """The ten levels inside each family, and among all of them (None)."""
    by_level: dict[int | None, list[Candidate]] = {}
    for candidate in sorted(candidates, key=lambda c: c.preference):
        if candidate.probability < MIN_PROBABILITY:
            continue
        by_level.setdefault(risk_level(candidate.odds), []).append(candidate)
    levels = range(1, len(settings.risk_band_starts) + 1)
    ladders = {
        family: [_select(level, (c for c in by_level.get(level, []) if c.market.family == family)) for level in levels]
        for family in MarketFamily
    }
    return {None: [_select(level, by_level.get(level, [])) for level in levels], **ladders}


def _select(level: int, best_first: Iterable[Candidate]) -> RiskLevelSelection:
    different: list[Candidate] = []  # never the same bet twice
    for candidate in best_first:
        if candidate.bet not in {c.bet for c in different}:
            different.append(candidate)
    # The best of each family first, the other bets only if the families are not enough.
    families: set[MarketFamily] = set()
    first_of_family, others = [], []
    for candidate in different:
        (others if candidate.market.family in families else first_of_family).append(candidate)
        families.add(candidate.market.family)
    main, *alternatives = [*first_of_family, *others] or [None]
    return RiskLevelSelection(level, main, tuple(alternatives[:MAX_ALTERNATIVES]))
