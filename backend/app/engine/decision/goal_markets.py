"""The goals markets the engine can price, and who wins each of their outcomes.

One rule per outcome (`GoalMarket.wins`), used both to add up its probability over
the exact scores and to settle it once the match is played.
"""

from dataclasses import dataclass

import numpy as np

from app.engine.statistical.coherent_scores import AWAY_GOALS, HOME_GOALS
from app.models.enums import MarketCategory

_RESULT_SIGNS = {
    "HOME": (1,), "DRAW": (0,), "AWAY": (-1,),
    "HOME_DRAW": (1, 0), "DRAW_AWAY": (0, -1), "HOME_AWAY": (1, -1),
}  # fmt: skip


@dataclass(frozen=True)
class GoalMarket:
    category: MarketCategory
    line: float | None = None
    team: str | None = None  # "HOME"/"AWAY", for team goals

    @property
    def codes(self) -> tuple[str, ...]:
        return {
            MarketCategory.MATCH_RESULT: ("HOME", "DRAW", "AWAY"),
            MarketCategory.DOUBLE_CHANCE: ("HOME_DRAW", "DRAW_AWAY", "HOME_AWAY"),
            MarketCategory.BOTH_TEAMS_TO_SCORE: ("YES", "NO"),
        }.get(self.category, ("OVER", "UNDER"))

    @property
    def family(self) -> str:
        """Markets of one family are the same bet at different prices: 1 and 1X,
        over 1.5 and over 2.5."""
        if self.category in (MarketCategory.MATCH_RESULT, MarketCategory.DOUBLE_CHANCE):
            return "RESULT"
        return f"{self.category.value}:{self.team}" if self.team else self.category.value

    def label(self, home_team: str, away_team: str) -> str:
        if self.category == MarketCategory.MATCH_RESULT:
            return "1X2"
        if self.category == MarketCategory.DOUBLE_CHANCE:
            return "Doppia chance"
        if self.category == MarketCategory.BOTH_TEAMS_TO_SCORE:
            return "Goal/No goal"
        if self.team:
            return f"Gol {home_team if self.team == 'HOME' else away_team} Over/Under {self.line}"
        return f"Over/Under {self.line} gol"

    def wins(self, code: str, home_goals, away_goals):
        """For one score, or for arrays of scores."""
        if code in _RESULT_SIGNS:
            return np.isin(np.sign(np.subtract(home_goals, away_goals)), _RESULT_SIGNS[code])
        if self.category == MarketCategory.BOTH_TEAMS_TO_SCORE:
            return (np.minimum(home_goals, away_goals) > 0) == (code == "YES")
        goals = {None: np.add(home_goals, away_goals), "HOME": home_goals, "AWAY": away_goals}[self.team]
        return np.greater(goals, self.line) == (code == "OVER")


Outcome = tuple[GoalMarket, str]

MATCH_RESULT = GoalMarket(MarketCategory.MATCH_RESULT)
OVER_UNDER_2_5 = GoalMarket(MarketCategory.TOTAL_GOALS, 2.5)

GOAL_MARKETS = (
    MATCH_RESULT,
    GoalMarket(MarketCategory.DOUBLE_CHANCE),
    *(GoalMarket(MarketCategory.TOTAL_GOALS, line) for line in (0.5, 1.5, 2.5, 3.5, 4.5, 5.5)),
    GoalMarket(MarketCategory.BOTH_TEAMS_TO_SCORE),
    *(GoalMarket(MarketCategory.TEAM_GOALS, line, team) for team in ("HOME", "AWAY") for line in (0.5, 1.5, 2.5)),
)

# Which exact scores win each outcome (11 x 11).
WINNING_SCORES: dict[Outcome, np.ndarray] = {
    (market, code): market.wins(code, HOME_GOALS, AWAY_GOALS) for market in GOAL_MARKETS for code in market.codes
}


def outcome_probabilities(score_matrix: np.ndarray) -> dict[Outcome, float]:
    return {outcome: float(score_matrix[cells].sum()) for outcome, cells in WINNING_SCORES.items()}
