from app.providers.football_data_co_uk.provider import (
    FootballDataCoUkProvider,
    season_label_to_code,
)
from tests.fixtures.synthetic_football_data_sample import SYNTHETIC_FOOTBALL_DATA_CSV


def test_season_label_to_code():
    assert season_label_to_code("2024/2025") == "2425"
    assert season_label_to_code("2023/2024") == "2324"


def test_build_csv_url():
    provider = FootballDataCoUkProvider()
    assert provider.build_csv_url("EPL", "2024/2025") == (
        "https://www.football-data.co.uk/mmz4281/2425/E0.csv"
    )
    assert provider.build_csv_url("SERIE_A", "2023/2024") == (
        "https://www.football-data.co.uk/mmz4281/2324/I1.csv"
    )


def test_parse_csv_extracts_results_and_generic_bookmaker_odds():
    provider = FootballDataCoUkProvider()
    records = provider.parse_csv(SYNTHETIC_FOOTBALL_DATA_CSV, "EPL", "2023/2024")

    assert len(records) == 3
    first = records[0]
    assert first.home_team_name == "Synthetic United"
    assert first.away_team_name == "Synthetic City"
    assert first.home_goals_ft == 2
    assert first.away_goals_ft == 1
    assert first.referee_name == "A. Referee"
    assert first.home_shots == 14
    assert first.home_corners == 7

    # Bookmaker odds discovered generically (Bet365, Pinnacle, Market Max/Avg).
    assert first.closing_odds_1x2["Bet365"] == {"H": 1.90, "D": 3.60, "A": 4.20}
    assert first.closing_odds_1x2["Pinnacle"] == {"H": 1.95, "D": 3.55, "A": 4.10}
    assert first.closing_odds_1x2["Market Average"] == {"H": 1.92, "D": 3.58, "A": 4.15}
    assert first.closing_odds_over_under_2_5["Bet365"] == {"OVER": 1.85, "UNDER": 1.95}

    # True closing-line columns ("B365CH", "PC>2.5", ...) are surfaced under a
    # separate "(closing)" bookmaker key, never conflated with the pre-closing
    # quote under the same bookmaker name.
    assert first.closing_odds_1x2["Bet365 (closing)"] == {"H": 1.88, "D": 3.65, "A": 4.10}
    assert first.closing_odds_1x2["Pinnacle (closing)"] == {"H": 1.93, "D": 3.50, "A": 4.05}
    assert first.closing_odds_over_under_2_5["Bet365 (closing)"] == {"OVER": 1.83, "UNDER": 1.97}
    assert first.closing_odds_over_under_2_5["Pinnacle (closing)"] == {"OVER": 1.86, "UNDER": 1.94}


def test_parse_csv_handles_kickoff_datetime():
    provider = FootballDataCoUkProvider()
    records = provider.parse_csv(SYNTHETIC_FOOTBALL_DATA_CSV, "EPL", "2023/2024")
    assert records[0].kickoff_utc.year == 2023
    assert records[0].kickoff_utc.month == 8
    assert records[0].kickoff_utc.day == 12
    assert records[0].kickoff_utc.hour == 14  # the file says 15:00, UK summer time


def test_parse_csv_skips_a_single_malformed_row_instead_of_failing_the_whole_season():
    """`FTHG`/`FTAG` are cast with a raw `int()` (unlike every other numeric
    column, which goes through `_safe_int`) — a non-numeric value here must
    not discard every other otherwise-good row in the same season's CSV."""
    provider = FootballDataCoUkProvider()
    lines = SYNTHETIC_FOOTBALL_DATA_CSV.strip().split("\n")
    header, rows = lines[0], lines[1:]
    bad_row = rows[1].replace(",0,0,D,0,0,D,", ",NOT_A_NUMBER,0,D,0,0,D,", 1)
    csv_with_bad_row = "\n".join([header, rows[0], bad_row, rows[2]])

    records = provider.parse_csv(csv_with_bad_row, "EPL", "2023/2024")

    assert len(records) == 2  # the malformed row is skipped, not the whole season
    home_teams = {r.home_team_name for r in records}
    assert home_teams == {"Synthetic United", "Synthetic Town"}


def test_parse_csv_reads_legacy_betbrain_market_odds():
    """Until 2018/19 the market average/maximum are published as BbAv/BbMx, and
    they are the only Over/Under 2.5 prices in the file."""
    csv_text = (
        "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,BbMxH,BbMxD,BbMxA,BbAvH,BbAvD,BbAvA,"
        "BbMx>2.5,BbAv>2.5,BbMx<2.5,BbAv<2.5\n"
        "E0,13/08/16,Synthetic United,Synthetic City,1,1,2.10,3.50,4.00,2.00,3.40,3.80,"
        "2.05,1.95,1.95,1.85\n"
    )
    record = FootballDataCoUkProvider().parse_csv(csv_text, "EPL", "2016/2017")[0]

    assert record.closing_odds_1x2["Market Average"] == {"H": 2.00, "D": 3.40, "A": 3.80}
    assert record.closing_odds_over_under_2_5["Market Average"] == {"OVER": 1.95, "UNDER": 1.85}
    assert record.closing_odds_over_under_2_5["Market Max"] == {"OVER": 2.05, "UNDER": 1.95}
