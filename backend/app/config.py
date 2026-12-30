from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql+psycopg://porvabet:porvabet_dev@localhost:5432/porvabet"

    # Provider configuration — populated only when the user has obtained real credentials.
    # Absence of a key must degrade gracefully (provider reports itself unavailable),
    # never fall back to fabricated data.
    api_football_key: str | None = None

    # football-data.org (category A — see DATA_SOURCES.md): free key from the
    # user's own account, used only to fetch the next matchday's fixtures for
    # Premier League/Serie A. Absence means FootballDataOrgFixtureProvider
    # degrades to is_available()=False, never a fabricated fixture.
    #
    # Also accepts FOOTBALL_DATA_API_KEY (without "_ORG"): this exact naming
    # mismatch was the real root cause of the key appearing "missing" across
    # several sessions even after the user set it — the env var was present
    # under the shorter name the whole time, but pydantic-settings only reads
    # the field's own name by default. Kept as a fallback rather than renamed
    # everywhere, since "_ORG" still matters to disambiguate from the
    # unrelated football-data.co.uk CSV source used elsewhere in this project.
    football_data_org_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("FOOTBALL_DATA_ORG_API_KEY", "FOOTBALL_DATA_API_KEY"),
    )

    # Betfair Exchange (official API, personal account — see DATA_SOURCES.md).
    # `betfair_app_key` must be a Delayed (free) Application Key — this project
    # never uses a Live App Key. All three optional; absence means
    # BetfairExchangeOddsProvider.is_available() returns False.
    betfair_app_key: str | None = None
    betfair_username: str | None = None
    betfair_password: str | None = None

    # The Odds API (the-odds-api.com — category E, see DATA_SOURCES.md).
    # Third-party commercial aggregator, free "Starter" plan (500 credits/
    # month, no credit card). Used as a fallback behind Betfair Exchange in
    # build_default_odds_provider_chain: same scarce free-tier budget is
    # conserved by only hitting it when Betfair is unavailable. Absence means
    # TheOddsApiOddsProvider.is_available() returns False.
    the_odds_api_key: str | None = None

    # Bzzoiro Sports Data (sports.bzzoiro.com): player data under evaluation, read only by
    # scripts/bsd_players.py. The site never uses it.
    bsd_api_key: SecretStr | None = None

    # Goals model: team strengths from past closing odds (MarketRatingsModel).
    # On because it beat the goals-only model on the 2025/26-2026/27 final check
    # (BACKTEST_SPEC.md). MARKET_RATINGS_ENABLED=false brings the old one back.
    market_ratings_enabled: bool = True

    # Risk levels are bands of the bookmaker's odds: level 1 starts at the first
    # number, level 2 at the second, and so on; the last one has no upper limit.
    # The only place where the bands are written: the page reads them from the API.
    risk_band_starts: tuple[float, ...] = (1.10, 1.15, 1.30, 1.50, 1.70, 2.00, 2.40, 3.00, 4.00, 6.00)
    # Margin assumed when a price has to be estimated: the one in the average
    # over/under 2.5 odds of 2025/26 and 2026/27 (6.7%).
    typical_margin: float = 0.067

    # Colour of an ePlay24 price: green when it gains on average, yellow when it loses up
    # to this share of the stake, grey beyond. The page reads it from the API.
    yellow_max_loss: float = 0.03

    cors_allow_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # The API has no login: it must only answer this PC. start.ps1/start.sh bind
    # it to 127.0.0.1; this is the second lock, rejecting any request addressed
    # to another host name (LAN address, or a web page abusing DNS rebinding).
    allowed_hosts: list[str] = ["127.0.0.1", "localhost"]

    env: str = "development"


settings = Settings()
