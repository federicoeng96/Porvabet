"""Corners, cards, fouls and shots: the probability of every line of every match.

No source publishes the bookmakers' odds for these markets, so nothing can confirm the
model: they are shown as "non verificato", with no alert and only an indicative value.
What can be checked is whether the probabilities come true: `scripts/count_line_report.py`
does it on past seasons, and the lines that fail are in `UNRELIABLE_MARKETS`.
"""

from dataclasses import dataclass
from datetime import date, datetime

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from app.engine.decision.markets import COUNT_MARKETS, MatchMarket, Outcome
from app.engine.decision.selection import Usual, pairings
from app.engine.statistical.count_ratings import SIDES, CountRatings, fit_count_ratings
from app.models.core import Competition, Season, Team
from app.models.enums import MarketCategory, MatchStatus
from app.models.match import Match
from app.models.stats import TeamMatchStats

MIN_TRAINING_MATCHES = 40
PROBABILITY_LIMITS = (0.001, 0.999)  # nothing in these counts is more certain than this

# Which columns of TeamMatchStats add up to each count. A red card counts one.
# How bookmakers count can differ: see "Regole di conteggio" in DATA_SOURCES.md.
COUNTED_COLUMNS = {
    MarketCategory.CORNERS: ("corners",),
    MarketCategory.CARDS: ("yellow_cards", "red_cards"),
    MarketCategory.FOULS: ("fouls_committed",),
    MarketCategory.SHOTS: ("shots",),
    MarketCategory.SHOTS_ON_TARGET: ("shots_on_target",),
}

# See `total_damping` in count_ratings.py. Cards and fouls don't need it.
TOTAL_DAMPING = {
    MarketCategory.CORNERS: 0.8,
    MarketCategory.SHOTS: 0.8,
    MarketCategory.SHOTS_ON_TARGET: 0.8,
}

# In these seasons the source counted Serie A shots in another way: 10 per team instead
# of 13, and one in two on target instead of one in three. Never used.
SHOT_COUNTS = (MarketCategory.SHOTS, MarketCategory.SHOTS_ON_TARGET)
SERIE_A_SHOTS_BREAK = (date(2018, 7, 1), date(2021, 9, 1))

# Lines whose past probabilities missed by 3 points or more somewhere, beyond chance
# (`scripts/count_line_report.py`, seasons up to 2024/25): never chosen automatically.
UNRELIABLE_MARKETS = frozenset(
    {
        MatchMarket(MarketCategory.CARDS, 3.5, "AWAY"),
        MatchMarket(MarketCategory.FOULS, 9.5, "HOME"),
        MatchMarket(MarketCategory.SHOTS, 24.5),
        MatchMarket(MarketCategory.SHOTS, 29.5),
        MatchMarket(MarketCategory.SHOTS, 30.5),
        MatchMarket(MarketCategory.SHOTS, 14.5, "HOME"),
        MatchMarket(MarketCategory.SHOTS, 13.5, "AWAY"),
    }
)


def count_of(stats, category: MarketCategory) -> int | None:
    """One team's count in one match. None: not in the data."""
    values = [getattr(stats, column) for column in COUNTED_COLUMNS[category]]
    return None if all(v is None for v in values) else sum(v or 0 for v in values)


@dataclass(frozen=True)
class PlayedMatch:
    match_id: int
    day: date
    home_team: str
    away_team: str
    counts: dict[MarketCategory, tuple[int, int]]  # home, away; only the usable ones


def load_played(db: Session, competition_id: int, before: datetime | None = None) -> list[PlayedMatch]:
    """The matches of a league played before a kickoff, oldest first."""
    home_team, away_team, home, away = aliased(Team), aliased(Team), aliased(TeamMatchStats), aliased(TeamMatchStats)
    query = (
        select(Match.id, Match.kickoff_utc, home_team.name, away_team.name, home, away)
        .join(Season, Season.id == Match.season_id)
        .join(home_team, home_team.id == Match.home_team_id)
        .join(away_team, away_team.id == Match.away_team_id)
        .join(home, (home.match_id == Match.id) & home.is_home)
        .join(away, (away.match_id == Match.id) & ~away.is_home)
        .where(Season.competition_id == competition_id, Match.status == MatchStatus.FINISHED)
        .order_by(Match.kickoff_utc, Match.id)
    )
    if before is not None:
        query = query.where(Match.kickoff_utc < before)
    is_serie_a = db.get(Competition, competition_id).code == "SERIE_A"
    played = []
    for match_id, kickoff, home_name, away_name, home_stats, away_stats in db.execute(query):
        day = kickoff.date()
        shots_differ = is_serie_a and SERIE_A_SHOTS_BREAK[0] <= day < SERIE_A_SHOTS_BREAK[1]
        counts = {}
        for category in COUNTED_COLUMNS:
            if shots_differ and category in SHOT_COUNTS:
                continue
            pair = count_of(home_stats, category), count_of(away_stats, category)
            if None not in pair:
                counts[category] = pair
        played.append(PlayedMatch(match_id, day, home_name, away_name, counts))
    return played


def fit_counts(category: MarketCategory, played: list[PlayedMatch], as_of: date) -> CountRatings | None:
    """None when too few matches have this count."""
    usable = [m for m in played if category in m.counts]
    if len(usable) < MIN_TRAINING_MATCHES:
        return None
    return fit_count_ratings(
        [m.home_team for m in usable],
        [m.away_team for m in usable],
        np.array([m.counts[category] for m in usable]),
        np.array([(as_of - m.day).days for m in usable]),
        total_damping=TOTAL_DAMPING.get(category, 1.0),
    )


def line_probabilities(
    category: MarketCategory, ratings: CountRatings, home_teams: list[str], away_teams: list[str]
) -> dict[Outcome, np.ndarray]:
    """Probability of every outcome of every line of one count, for each match."""
    up_to = ratings.probabilities(home_teams, away_teams).cumsum(axis=-1)
    out = {}
    for market in COUNT_MARKETS:
        if market.category == category:
            under = up_to[:, SIDES.index(market.team), int(market.line)].clip(*PROBABILITY_LIMITS)
            out[market, "OVER"], out[market, "UNDER"] = 1 - under, under
    return out


@dataclass(frozen=True)
class CountPrediction:
    probability: float
    usual: Usual
    n_matches: int


class CountPredictor:
    """Every count of one league, fitted on the matches played before one day."""

    def __init__(self, played: list[PlayedMatch], as_of: date) -> None:
        self.ratings = {}
        self.usual: dict[Outcome, Usual] = {}
        homes, aways = pairings([(m.day, m.home_team, m.away_team) for m in played])
        for category in COUNTED_COLUMNS:
            ratings = fit_counts(category, played, as_of)
            if ratings is not None:
                known = [i for i in range(len(homes)) if homes[i] in ratings.teams and aways[i] in ratings.teams]
                league = line_probabilities(category, ratings, [homes[i] for i in known], [aways[i] for i in known])
                self.ratings[category] = ratings
                self.usual.update({outcome: Usual.among(p) for outcome, p in league.items()})

    def predict(self, home_team: str, away_team: str) -> dict[Outcome, CountPrediction]:
        """Empty for the counts of a team never seen before."""
        return {
            outcome: CountPrediction(float(p[0]), self.usual[outcome], ratings.n_matches)
            for category, ratings in self.ratings.items()
            if home_team in ratings.teams and away_team in ratings.teams
            for outcome, p in line_probabilities(category, ratings, [home_team], [away_team]).items()
        }
