"""Loads real historical match data (matches + closing odds) from the dev DB
into the DTOs `app.backtest.runner` expects.

Shared between `scripts/persist_backtest_results.py` and
`scripts/calibrate_risk_weights.py` (previously duplicated only in the
former) — kept here rather than in either script because a plain script
cannot import from another script (`python scripts/foo.py` puts the
script's own directory, not the project root, on `sys.path`), and because
this is genuinely reusable data-loading logic rather than one-off CLI glue.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import Competition, Season
from app.models.enums import MarketCategory
from app.models.market import Market, MarketOutcome, OddsQuote
from app.models.match import Match
from app.providers.base.dto import HistoricalMatchRecord


def load_season_matches(
    db: Session, competition_code: str, season_labels: set[str] | None = None
) -> list[Match]:
    """`season_labels=None` (the default) means every ingested season for
    this competition — `Match.home_goals_ft.is_not(None)` below already
    restricts to played matches, which in this project's real ingested data
    is equivalent to "every season currently in `ALL_SEASONS`"
    (`scripts/persist_backtest_results.py`) without needing that allowlist
    duplicated here. Pass `season_labels` explicitly to reproduce a prior
    run's exact season set instead of "whatever is in the DB today"."""
    comp = db.scalar(select(Competition).where(Competition.code == competition_code))
    seasons = db.scalars(select(Season).where(Season.competition_id == comp.id)).all()
    if season_labels is not None:
        seasons = [s for s in seasons if s.label in season_labels]
    season_ids = [s.id for s in seasons]
    return list(
        db.scalars(select(Match).where(Match.season_id.in_(season_ids), Match.home_goals_ft.is_not(None))).all()
    )


def load_quotes_by_match(
    db: Session, match_ids: list[int], bookmakers: tuple[str, ...] | None = None
) -> dict[int, tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]]]:
    """match_id -> (1X2 odds, over/under 2.5 odds), each `{bookmaker: {outcome: odds}}`.
    One query: a goals-model fit needs the quotes of thousands of matches."""
    query = (
        select(Market.match_id, Market.category, MarketOutcome.code, OddsQuote.bookmaker, OddsQuote.decimal_odds)
        .join(MarketOutcome, MarketOutcome.market_id == Market.id)
        .join(OddsQuote, OddsQuote.market_outcome_id == MarketOutcome.id)
        .where(
            Market.match_id.in_(match_ids),
            Market.category.in_([MarketCategory.MATCH_RESULT, MarketCategory.TOTAL_GOALS]),
        )
        .order_by(Market.id, MarketOutcome.id, OddsQuote.id)
    )
    if bookmakers is not None:
        query = query.where(OddsQuote.bookmaker.in_(bookmakers))
    quotes = {match_id: ({}, {}) for match_id in match_ids}
    for match_id, category, code, bookmaker, decimal_odds in db.execute(query):
        result, over_under = quotes[match_id]
        if category == MarketCategory.MATCH_RESULT:
            result.setdefault(bookmaker, {})[{"HOME": "H", "DRAW": "D", "AWAY": "A"}[code]] = decimal_odds
        else:
            over_under.setdefault(bookmaker, {})[code] = decimal_odds
    return quotes


def load_goal_records(db: Session, competition_code: str, matches: list[Match]) -> list[HistoricalMatchRecord]:
    quotes = load_quotes_by_match(db, [m.id for m in matches])
    return [
        HistoricalMatchRecord(
            competition_code=competition_code,
            season_label="multi",
            kickoff_utc=m.kickoff_utc,
            home_team_name=m.home_team.name,
            away_team_name=m.away_team.name,
            home_goals_ft=m.home_goals_ft,
            away_goals_ft=m.away_goals_ft,
            home_goals_ht=m.home_goals_ht,
            away_goals_ht=m.away_goals_ht,
            closing_odds_1x2=quotes[m.id][0],
            closing_odds_over_under_2_5=quotes[m.id][1],
        )
        for m in matches
    ]
