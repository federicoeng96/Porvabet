#!/usr/bin/env python3
"""Ingest REAL historical match data from football-data.co.uk.

Downloads multiple seasons of Premier League and/or Serie A results + closing
bookmaker odds and upserts them into the database via
`app.ingestion.updates`. This is the real counterpart to
`scripts/seed_dev_fixture.py` (which is synthetic-only) — running this script
requires actual outbound network access to football-data.co.uk.

Usage:
    python scripts/ingest_football_data.py --competitions EPL SERIE_A --seasons 2015 2024

`--seasons START END` ingests season labels "START/START+1" through
"END/END+1" inclusive (e.g. `--seasons 2015 2024` ingests 2015/2016 through
2024/2025, 10 seasons). Without it, END is the season currently being played,
so the model never silently trains on a history that stops years ago. The site
updates twice a week: refresh just the current season with e.g.
`--seasons 2026 2026`.
"""

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal
from app.ingestion.source_registry import SOURCE_REGISTRY
from app.ingestion.updates import update_results
from app.models.core import Source
from app.providers.football_data_co_uk.provider import FootballDataCoUkProvider


def season_labels(start_year: int, end_year: int) -> list[str]:
    return [f"{y}/{y + 1}" for y in range(start_year, end_year + 1)]


def current_season_start_year(today: date) -> int:
    """Seasons run July to June, same convention as `get_or_create_season`."""
    return today.year if today.month >= 7 else today.year - 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--competitions", nargs="+", default=["EPL", "SERIE_A"], choices=["EPL", "SERIE_A"])
    parser.add_argument(
        "--seasons",
        nargs=2,
        type=int,
        metavar=("START", "END"),
        default=(2015, current_season_start_year(date.today())),
    )
    args = parser.parse_args()

    provider = FootballDataCoUkProvider()
    with SessionLocal() as db:
        _seed_sources(db)
        outcomes = [
            update_results(db, provider, competition, season_label)
            for competition in args.competitions
            for season_label in season_labels(*args.seasons)
        ]
    print(f"\nFine: {sum(outcomes)} file su {len(outcomes)} scaricati da football-data.co.uk.")
    if not all(outcomes):
        sys.exit(1)


def _seed_sources(db) -> None:
    for definition in SOURCE_REGISTRY:
        existing = db.query(Source).filter(Source.key == definition.key).one_or_none()
        if existing is None:
            db.add(
                Source(
                    key=definition.key,
                    name=definition.name,
                    category=definition.category,
                    is_implemented=definition.is_implemented,
                    notes=definition.notes,
                )
            )
    db.commit()


if __name__ == "__main__":
    main()
