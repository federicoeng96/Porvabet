"""The names bookmakers give to a club, brought back to the one Porvabet uses.

Never a guess: a name is recognized only when it is written here, or when it differs by
"FC", "AC", "Utd" and the like. An unknown one comes back with the closest known name, for
the user to decide.
"""

from collections.abc import Iterable
from difflib import get_close_matches

from app.ingestion.match_ingestion import (
    FOOTBALL_DATA_ORG_TEAM_NAME_ALIASES,
    UNDERSTAT_TEAM_NAME_ALIASES,
    canonicalize_team_name,
)

# Seen on betting sites and in newspapers, besides the names of the two data sources.
_OTHER_NAMES = {
    "Nottingham": "Nott'm Forest",
    "Nottm Forest": "Nott'm Forest",
    "Notts Forest": "Nott'm Forest",
    "Forest": "Nott'm Forest",
    "Man C": "Man City",
    "Man U": "Man United",
    "Wolverhampton": "Wolves",
    "West Bromwich": "West Brom",
    "Brighton Hove": "Brighton",
    "Brighton & Hove": "Brighton",
    "Spurs": "Tottenham",
    "Palace": "Crystal Palace",
    "C Palace": "Crystal Palace",
    "Villa": "Aston Villa",
    "Leicester City": "Leicester",
    "Inter Milan": "Inter",
    "Inter Milano": "Inter",
    "Internazionale": "Inter",
    "Milan AC": "Milan",
    "Juve": "Juventus",
    "Hellas": "Verona",
    "Parma Calcio": "Parma",
}

_NOT_THE_NAME = {"fc", "afc", "cfc", "ac", "as", "acf", "bc", "ss", "ssc", "us", "calcio", "1907", "1909", "1913", "1919"}
_SHORT = {"utd": "united", "man": "manchester"}


def club_key(name: str) -> str:
    """Equal for "Man Utd", "Manchester United" and "Manchester United FC"."""
    words = canonicalize_team_name(name).split("_")
    return "_".join(_SHORT.get(w, w) for w in words if w not in _NOT_THE_NAME)


_KNOWN = {
    club_key(alias): name
    for names in (UNDERSTAT_TEAM_NAME_ALIASES, FOOTBALL_DATA_ORG_TEAM_NAME_ALIASES, _OTHER_NAMES)
    for alias, name in names.items()
}
_KNOWN |= {club_key(name): name for name in _KNOWN.values()}


class TeamNames:
    def __init__(self, in_database: Iterable[str]) -> None:
        self.names = _KNOWN | {club_key(name): name for name in in_database}

    def find(self, name: str) -> str | None:
        return self.names.get(club_key(name))

    def closest(self, name: str) -> str | None:
        found = get_close_matches(club_key(name), self.names, n=1, cutoff=0.7)
        return self.names[found[0]] if found else None
