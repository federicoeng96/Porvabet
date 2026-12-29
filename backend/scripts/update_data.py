#!/usr/bin/env python3
"""Brings the database up to date: what `Porvabet.cmd` runs at every start.

- Results, statistics, xG and closing odds of the current season (of every
  season since 2015/16 when the database is still empty).
- Upcoming matches with their current odds.

Both from football-data.co.uk, no key needed. With a football-data.org key the
calendar of the next matchday is added too. Exit code 1 if any football-data.co.uk
file failed: the rest is saved anyway, and the site says which data is old.

Usage:
    python scripts/update_data.py
"""

import sys
from datetime import date
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal
from app.ingestion.updates import (
    COMPETITIONS,
    update_fixtures,
    update_org_fixtures,
    update_results,
)
from app.models.enums import MatchStatus
from app.models.match import Match
from app.providers.football_data_co_uk.provider import FootballDataCoUkProvider, season_label_for
from app.providers.football_data_org.provider import FootballDataOrgFixtureProvider

FIRST_SEASON = 2015


def main() -> None:
    provider = FootballDataCoUkProvider()
    current = season_label_for(date.today())
    with SessionLocal() as db:
        seasons = [current]
        if db.scalar(select(Match.id).where(Match.status == MatchStatus.FINISHED).limit(1)) is None:
            print("  Primo avvio: scarico tutte le stagioni dal 2015/16, ci vogliono circa 10 minuti.")
            seasons = [f"{y}/{y + 1}" for y in range(FIRST_SEASON, int(current[:4]) + 1)]
        outcomes = [update_results(db, provider, c, s) for c in COMPETITIONS for s in seasons]
        outcomes.append(update_fixtures(db, provider))
        update_org_fixtures(db, FootballDataOrgFixtureProvider())
    if not all(outcomes):
        sys.exit(1)


if __name__ == "__main__":
    main()
