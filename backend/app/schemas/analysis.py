from datetime import datetime

from pydantic import BaseModel

from app.engine.decision.selection import Reason
from app.models.enums import MarketFamily


class AlertOut(BaseModel):
    level: str
    discrepancy_pct: float
    explanation: str


class TypedPriceOut(BaseModel):
    """What the user last wrote about a selection on one site."""

    bookmaker_id: int
    odds: float | None  # None: the site doesn't have this selection
    entered_at: datetime


class SiteCheckOut(BaseModel):
    bookmaker_id: int | None  # the site of the price being judged; None: a typical price
    probability: float
    others: int  # how many other sites it comes from


class MarketViewOut(BaseModel):
    """What the market says about a selection (market_check.py)."""

    checks: list[SiteCheckOut] = []  # only with at least two other sites
    probability: float | None = None  # to compare the model with; one site is enough
    model_is_far: bool = False


class SelectionOut(BaseModel):
    market_outcome_id: int
    prices: list[TypedPriceOut] = []  # only the active sites (see typed_prices.py)
    market: MarketViewOut
    price_family: str  # as in bookmaker_comparison.py
    family: MarketFamily
    market_category: str
    market_label: str
    outcome_label: str
    probability: float  # final: model and market blended
    usual_probability: float | None = None  # average in the matches of the league
    model_probability: float | None = None
    # Fair market probability; None = no reference odds, shown as "non verificato"
    # with no value and no alert.
    market_probability: float | None = None
    # The odds that decided the risk level, and where they come from: the site of the best
    # typed price, "Market Average" or "stimata" (no real price: value is None).
    bookmaker_odds: float | None
    bookmaker_name: str | None
    # What bookmakers usually pay: "Market Average" or, without it, "stimata".
    typical_odds: float
    typical_source: str
    fair_odds: float
    yellow_max_loss: float  # same for every selection: see config.py
    reason: Reason  # why it was chosen; means nothing for an outcome not in `choices`
    value: float | None
    uncertainty: float
    confidence: float
    alert: AlertOut | None = None


class RiskBandOut(BaseModel):
    """Odds from min_odds up to, but not including, max_odds (None: no limit)."""

    risk_level: int
    min_odds: float
    max_odds: float | None


class MarketOut(BaseModel):
    family: MarketFamily
    label: str
    # False: its past probabilities were too often wrong, so it is never chosen.
    reliable: bool
    outcomes: list[SelectionOut]


class OtherOutcomeOut(BaseModel):
    outcome_label: str
    prices: list[TypedPriceOut]


class OtherMarketOut(BaseModel):
    """A market with prices but no probability of ours."""

    label: str
    outcomes: list[OtherOutcomeOut]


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
    bands: list[RiskBandOut]
    markets: list[MarketOut] = []
    other_markets: list[OtherMarketOut] = []
    # For "ALL" and for each family, the market_outcome_ids chosen at each of the ten
    # levels: the main selection first, then the alternatives. Empty: nothing in the band.
    choices: dict[str, list[list[int]]] = {}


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
