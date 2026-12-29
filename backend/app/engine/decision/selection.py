"""For each risk level, the best selection whose odds fall in that level's band, plus
up to two alternatives from the same band. An empty band stays empty."""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from app.config import settings
from app.engine.decision.final_probability import REFERENCE_BOOKMAKER
from app.engine.decision.goal_markets import MATCH_RESULT, GoalMarket, Outcome
from app.engine.decision.risk_level import EPLAY24, ESTIMATED, estimated_odds, risk_level
from app.engine.decision.value import MAX_PLAUSIBLE_VALUE, expected_value
from app.models.enums import MarketCategory

# Reliability: average gap between the final probabilities and what happened, by
# market, in 2017/18-2024/25 (`scripts/risk_level_report.py`). The gaps are small and
# partly chance: they only decide between selections of nearly the same value.
TYPICAL_ERROR = {
    MarketCategory.MATCH_RESULT: 0.008,
    MarketCategory.DOUBLE_CHANCE: 0.008,
    MarketCategory.TOTAL_GOALS: 0.003,
    MarketCategory.BOTH_TEAMS_TO_SCORE: 0.014,
    MarketCategory.TEAM_GOALS: 0.010,
}
MAX_ALTERNATIVES = 2


@dataclass(frozen=True)
class Candidate:
    market: GoalMarket
    code: str
    probability: float  # final
    odds: float
    odds_source: str  # EPLAY24, REFERENCE_BOOKMAKER or ESTIMATED
    verified: bool = True  # False: no market reference, so no value

    @property
    def value(self) -> float | None:
        """None when there is nothing real to compute it from: an estimated price
        comes from the probability itself."""
        if not self.verified or self.odds_source == ESTIMATED:
            return None
        return expected_value(self.probability, self.odds)

    @property
    def score(self) -> float:
        """Expected return if the probability were wrong by as much as it usually is."""
        return expected_value(self.probability - TYPICAL_ERROR[self.market.category], self.odds)

    @property
    def suspicious(self) -> bool:
        return self.value is not None and self.value > MAX_PLAUSIBLE_VALUE


@dataclass(frozen=True)
class RiskLevelSelection:
    risk_level: int
    main: Candidate | None  # None: no selection has odds in this band
    alternatives: tuple[Candidate, ...] = ()


def build_candidates(
    probabilities: Mapping[Outcome, float],
    average_odds: Mapping[Outcome, float],
    eplay24_odds: Mapping[Outcome, float],
    verified: Mapping[Outcome, bool],
) -> list[Candidate]:
    estimates = _estimates(probabilities)
    candidates = []
    for (market, code), probability in probabilities.items():
        odds, source = next(
            (prices[market, code], name)
            for prices, name in (
                (eplay24_odds, EPLAY24),
                (average_odds, REFERENCE_BOOKMAKER),
                (estimates, ESTIMATED),
            )
            if (market, code) in prices
        )
        candidates.append(Candidate(market, code, probability, odds, source, verified[market, code]))
    return candidates


def _estimates(probabilities: Mapping[Outcome, float]) -> dict[Outcome, float]:
    # Each outcome against its opposite, except 1X2 where the margin is on three.
    p = np.array(list(probabilities.values()))
    estimates = dict(zip(probabilities, estimated_odds(np.stack([p, 1 - p], axis=1))[:, 0], strict=True))
    three_way = estimated_odds(np.array([probabilities[MATCH_RESULT, code] for code in MATCH_RESULT.codes]))
    estimates.update({(MATCH_RESULT, code): odds for code, odds in zip(MATCH_RESULT.codes, three_way, strict=True)})
    return {outcome: float(odds) for outcome, odds in estimates.items()}


def build_risk_ladder(candidates: list[Candidate]) -> list[RiskLevelSelection]:
    by_level: dict[int | None, list[Candidate]] = {}
    for candidate in candidates:
        by_level.setdefault(risk_level(candidate.odds), []).append(candidate)
    return [_select(level, by_level.get(level, [])) for level in range(1, len(settings.risk_band_starts) + 1)]


def _select(level: int, in_band: list[Candidate]) -> RiskLevelSelection:
    # A price to double-check is never preferred to a normal one.
    ranked = sorted(in_band, key=lambda c: (c.suspicious, -c.score))
    picked: list[Candidate] = []
    for candidate in ranked:
        if candidate.market.family not in {c.market.family for c in picked}:
            picked.append(candidate)
    main, *alternatives = picked or [None]
    return RiskLevelSelection(level, main, tuple(alternatives[:MAX_ALTERNATIVES]))
