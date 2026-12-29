from datetime import datetime

from pydantic import BaseModel


class AlertOut(BaseModel):
    level: str
    discrepancy_pct: float
    explanation: str


class SelectionOut(BaseModel):
    market_outcome_id: int
    # Last ePlay24 price typed in by the user, if any (see bet_register.py).
    eplay24_odds: float | None = None
    eplay24_entered_at: datetime | None = None
    market_category: str
    market_label: str
    outcome_label: str
    probability: float  # final: model and market blended
    model_probability: float | None = None
    # Fair market probability; None = no reference odds, shown as "non verificato"
    # with no value and no alert.
    market_probability: float | None = None
    # The odds that decide the risk level, and where they come from: "ePlay24",
    # "Market Average" or "stimata" (no real price: value is None).
    bookmaker_odds: float | None
    bookmaker_name: str | None
    fair_odds: float
    value: float | None
    uncertainty: float
    confidence: float
    rationale: str
    alert: AlertOut | None = None


class RiskLevelOut(BaseModel):
    risk_level: int
    # The band: odds from min_odds up to, but not including, max_odds (None: no limit).
    min_odds: float
    max_odds: float | None
    main: SelectionOut | None  # None: no selection has odds in this band
    alternatives: list[SelectionOut]


class NoOddsEstimateOut(BaseModel):
    """A corners/cards/fouls estimate: no source publishes their odds, so there is
    no value and no risk level. One row per outcome."""

    market_outcome_id: int
    eplay24_odds: float | None = None
    eplay24_entered_at: datetime | None = None
    market_category: str
    market_label: str
    outcome_label: str
    line: float | None
    probability: float
    fair_odds: float
    note: str


class MatchSummaryOut(BaseModel):
    id: int
    competition_code: str
    kickoff_utc: datetime
    home_team: str
    away_team: str
    status: str
    has_current_analysis: bool


class MatchDetailOut(MatchSummaryOut):
    analysis_version_id: int | None
    computed_at: datetime | None
    risk_levels: list[RiskLevelOut]
    additional_estimates: list[NoOddsEstimateOut] = []


class MatchTableRowOut(BaseModel):
    id: int
    kickoff_utc: datetime
    home_team: str
    away_team: str
    risk_level: int
    selection: SelectionOut | None  # None: no selection has odds in this band


class RefreshResultOut(BaseModel):
    match_id: int
    analysis_version_id: int
    risk_levels_computed: int


class BatchAnalyzeRequest(BaseModel):
    # None = every match in the DB; otherwise exactly the given ids (e.g. the
    # set currently displayed in the frontend table) — see matches.py.
    match_ids: list[int] | None = None


class BatchRefreshItemOut(BaseModel):
    match_id: int
    status: str  # "ok" | "insufficient_data" | "error"
    analysis_version_id: int | None = None
    risk_levels_computed: int | None = None
    error: str | None = None


class BatchRefreshResultOut(BaseModel):
    total: int
    succeeded: int
    insufficient_data: int
    failed: int
    results: list[BatchRefreshItemOut]
