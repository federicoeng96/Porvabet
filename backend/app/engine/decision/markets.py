"""The markets the engine can price, and who wins each of their outcomes.

One rule per outcome (`MatchMarket.wins`), used both to add up its probability and to
settle it once the match is played.
"""

from dataclasses import dataclass

import numpy as np

from app.engine.statistical.coherent_scores import AWAY_GOALS, HOME_GOALS
from app.models.enums import MarketCategory, MarketFamily

_RESULT_SIGNS = {
    "HOME": (1,), "DRAW": (0,), "AWAY": (-1,),
    "HOME_DRAW": (1, 0), "DRAW_AWAY": (0, -1), "HOME_AWAY": (1, -1),
}  # fmt: skip


_FAMILIES = {
    MarketCategory.MATCH_RESULT: MarketFamily.RESULT,
    MarketCategory.DOUBLE_CHANCE: MarketFamily.RESULT,
    MarketCategory.TOTAL_GOALS: MarketFamily.GOALS,
    MarketCategory.BOTH_TEAMS_TO_SCORE: MarketFamily.GOALS,
    MarketCategory.TEAM_GOALS: MarketFamily.GOALS,
    MarketCategory.CORNERS: MarketFamily.CORNERS,
    MarketCategory.CORNERS_RESULT: MarketFamily.CORNERS,
    MarketCategory.CARDS: MarketFamily.CARDS,
    MarketCategory.FOULS: MarketFamily.FOULS,
    MarketCategory.SHOTS: MarketFamily.SHOTS,
    MarketCategory.SHOTS_ON_TARGET: MarketFamily.SHOTS,
}

# What the over/under markets count.
_COUNTED = {
    MarketCategory.TOTAL_GOALS: "gol",
    MarketCategory.TEAM_GOALS: "gol",
    MarketCategory.CORNERS: "corner",
    MarketCategory.CARDS: "cartellini",
    MarketCategory.FOULS: "falli",
    MarketCategory.SHOTS: "tiri",
    MarketCategory.SHOTS_ON_TARGET: "tiri in porta",
}


@dataclass(frozen=True)
class MatchMarket:
    category: MarketCategory
    line: float | None = None
    team: str | None = None  # "HOME"/"AWAY" when only one team counts

    @property
    def codes(self) -> tuple[str, ...]:
        return {
            MarketCategory.MATCH_RESULT: ("HOME", "DRAW", "AWAY"),
            MarketCategory.CORNERS_RESULT: ("HOME", "DRAW", "AWAY"),
            MarketCategory.DOUBLE_CHANCE: ("HOME_DRAW", "DRAW_AWAY", "HOME_AWAY"),
            MarketCategory.BOTH_TEAMS_TO_SCORE: ("YES", "NO"),
        }.get(self.category, ("OVER", "UNDER"))

    @property
    def family(self) -> MarketFamily:
        return _FAMILIES[self.category]

    @property
    def bet(self) -> tuple:
        """Over 1.5 and over 2.5 are the same bet at different prices."""
        return self.category, self.team

    def label(self, home_team: str, away_team: str) -> str:
        if self.category == MarketCategory.MATCH_RESULT:
            return "1X2"
        if self.category == MarketCategory.CORNERS_RESULT:
            return "1X2 corner"
        if self.category == MarketCategory.DOUBLE_CHANCE:
            return "Doppia chance"
        if self.category == MarketCategory.BOTH_TEAMS_TO_SCORE:
            return "Goal/No goal"
        counted = _COUNTED[self.category]
        if self.team:
            return f"{counted.capitalize()} {home_team if self.team == 'HOME' else away_team} Over/Under {self.line}"
        return f"Over/Under {self.line} {counted}"

    def wins(self, code: str, home_goals, away_goals):
        """For one match, or for arrays of matches. Corners, cards, fouls and shots take
        the two teams' counts in place of the goals."""
        if code in _RESULT_SIGNS:
            return np.isin(np.sign(np.subtract(home_goals, away_goals)), _RESULT_SIGNS[code])
        if self.category == MarketCategory.BOTH_TEAMS_TO_SCORE:
            return (np.minimum(home_goals, away_goals) > 0) == (code == "YES")
        goals = {None: np.add(home_goals, away_goals), "HOME": home_goals, "AWAY": away_goals}[self.team]
        return np.greater(goals, self.line) == (code == "OVER")


Outcome = tuple[MatchMarket, str]

MATCH_RESULT = MatchMarket(MarketCategory.MATCH_RESULT)
OVER_UNDER_2_5 = MatchMarket(MarketCategory.TOTAL_GOALS, 2.5)

GOAL_MARKETS = (
    MATCH_RESULT,
    MatchMarket(MarketCategory.DOUBLE_CHANCE),
    *(MatchMarket(MarketCategory.TOTAL_GOALS, line) for line in (0.5, 1.5, 2.5, 3.5, 4.5, 5.5)),
    MatchMarket(MarketCategory.BOTH_TEAMS_TO_SCORE),
    *(MatchMarket(MarketCategory.TEAM_GOALS, line, team) for team in ("HOME", "AWAY") for line in (0.5, 1.5, 2.5)),
)


def _steps(first: float, last: float) -> tuple[float, ...]:
    return tuple(first + i for i in range(int(last - first) + 1))


# Lines for both teams together and for each team, from the ones that almost always
# go over to the ones that almost never do, so that every risk level finds some.
COUNT_LINES = {
    MarketCategory.CORNERS: (_steps(7.5, 13.5), _steps(2.5, 7.5)),
    MarketCategory.CARDS: (_steps(2.5, 6.5), _steps(0.5, 3.5)),
    MarketCategory.FOULS: (_steps(19.5, 29.5), _steps(8.5, 15.5)),
    MarketCategory.SHOTS: (_steps(20.5, 30.5), _steps(8.5, 17.5)),
    MarketCategory.SHOTS_ON_TARGET: (_steps(5.5, 11.5), _steps(2.5, 6.5)),
}
COUNT_MARKETS = tuple(
    MatchMarket(category, line, team)
    for category, (total_lines, team_lines) in COUNT_LINES.items()
    for team, lines in ((None, total_lines), ("HOME", team_lines), ("AWAY", team_lines))
    for line in lines
)
MARKETS = (*GOAL_MARKETS, *COUNT_MARKETS)

# How many different bets each family has. 1X2 and double chance are one: they both come
# from which team is stronger.
BETS_IN_FAMILY = {
    family: 1 if family == MarketFamily.RESULT else len({m.bet for m in MARKETS if m.family == family})
    for family in MarketFamily
}

# Which exact scores win each outcome (11 x 11).
WINNING_SCORES: dict[Outcome, np.ndarray] = {
    (market, code): market.wins(code, HOME_GOALS, AWAY_GOALS) for market in GOAL_MARKETS for code in market.codes
}


def outcome_probabilities(score_matrix: np.ndarray) -> dict[Outcome, float]:
    return {outcome: float(score_matrix[cells].sum()) for outcome, cells in WINNING_SCORES.items()}


def outcome_probabilities_by_match(score_matrices: np.ndarray) -> dict[Outcome, np.ndarray]:
    """The same for many matches (matches x 11 x 11)."""
    return {outcome: score_matrices[:, cells].sum(axis=1) for outcome, cells in WINNING_SCORES.items()}
