from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.market_view import market_view
from app.config import settings
from app.engine.decision import analysis_runner
from app.engine.decision.analysis_runner import InsufficientDataError, run_analysis_for_match
from app.engine.decision.bookmaker_comparison import price_family
from app.engine.decision.count_markets import UNRELIABLE_MARKETS
from app.engine.decision.market_check import NOTHING, check_outcomes
from app.engine.decision.markets import MARKETS, MatchMarket
from app.engine.decision.risk_level import risk_band
from app.engine.decision.selection import reason_for
from app.engine.decision.typed_prices import last_odds, market_of
from app.models.bookmaker import TypedOdds
from app.models.enums import MarketFamily, MatchStatus
from app.models.market import Market, MarketOutcome
from app.models.match import Match
from app.models.prediction import Alert, AnalysisVersion, Prediction, RiskSelection
from app.schemas.analysis import (
    AlertOut,
    BatchAnalyzeRequest,
    BatchRefreshItemOut,
    BatchRefreshResultOut,
    MarketOut,
    MatchDetailOut,
    MatchSummaryOut,
    MatchTableRowOut,
    OtherMarketOut,
    OtherOutcomeOut,
    RefreshResultOut,
    RiskBandOut,
    SelectionOut,
    TypedPriceOut,
)

router = APIRouter(prefix="/matches", tags=["matches"])


def _prices_out(prices: list[TypedOdds]) -> list[TypedPriceOut]:
    return [TypedPriceOut(bookmaker_id=p.bookmaker_id, odds=p.decimal_odds, entered_at=p.entered_at) for p in prices]


def _selections_out(db: Session, rows: list[tuple[Prediction, MarketOutcome, Market]]) -> list[SelectionOut]:
    alerts = {
        a.prediction_id: a
        for a in db.scalars(select(Alert).where(Alert.prediction_id.in_([prediction.id for prediction, _, _ in rows])))
    }
    typed = last_odds(db, [outcome.id for _, outcome, _ in rows])
    checks = check_outcomes(db, typed)
    out = []
    for prediction, outcome, market in rows:
        alert = alerts.get(prediction.id)
        out.append(
            SelectionOut(
                market_outcome_id=outcome.id,
                prices=_prices_out(typed.get(outcome.id, [])),
                market=market_view(prediction, checks.get(outcome.id, NOTHING)),
                price_family=price_family(market),
                family=MatchMarket(market.category).family,
                market_category=market.category.value,
                market_label=market.label,
                outcome_label=outcome.code,
                probability=prediction.probability,
                usual_probability=prediction.usual_probability,
                bookmaker_odds=prediction.bookmaker_odds,
                bookmaker_name=prediction.bookmaker_name,
                typical_odds=prediction.typical_odds,
                typical_source=prediction.typical_source,
                fair_odds=prediction.fair_odds,
                yellow_max_loss=settings.yellow_max_loss,
                reason=reason_for(
                    market.category,
                    prediction.probability,
                    prediction.usual_probability,
                    prediction.bookmaker_odds,
                    prediction.value,
                ),
                model_probability=prediction.model_probability,
                market_probability=prediction.market_probability,
                value=prediction.value,
                uncertainty=prediction.uncertainty,
                confidence=prediction.confidence,
                alert=(
                    AlertOut(
                        level=alert.level.value,
                        discrepancy_pct=alert.discrepancy_pct,
                        explanation=alert.explanation,
                    )
                    # Without a market reference there is nothing to be alarmed about.
                    if alert and prediction.market_probability is not None
                    else None
                ),
            )
        )
    return out


def _markets_out(db: Session, match: Match, analysis_version_id: int) -> list[MarketOut]:
    """Every market of the analysis, in the order of `MARKETS`."""
    rows = db.execute(
        select(Prediction, MarketOutcome, Market)
        .join(MarketOutcome, MarketOutcome.id == Prediction.market_outcome_id)
        .join(Market, Market.id == MarketOutcome.market_id)
        .where(Prediction.analysis_version_id == analysis_version_id)
        .order_by(Prediction.id)
    ).all()
    by_market: dict[MatchMarket, list[SelectionOut]] = {}
    for (_, _, market), selection in zip(rows, _selections_out(db, rows), strict=True):
        by_market.setdefault(market_of(market, match), []).append(selection)
    return [
        MarketOut(
            family=market.family,
            label=by_market[market][0].market_label,
            reliable=market not in UNRELIABLE_MARKETS,
            outcomes=by_market[market],
        )
        for market in MARKETS
        if market in by_market
    ]


def _other_markets_out(db: Session, match: Match, markets: list[MarketOut]) -> list[OtherMarketOut]:
    """The imported prices on the outcomes that are not in `markets`."""
    shown = {o.market_outcome_id for market in markets for o in market.outcomes}
    rows = db.execute(
        select(MarketOutcome, Market)
        .join(Market, Market.id == MarketOutcome.market_id)
        .where(Market.match_id == match.id, MarketOutcome.id.not_in(shown))
        .order_by(Market.id, MarketOutcome.id)
    ).all()
    typed = last_odds(db, [outcome.id for outcome, _ in rows])
    others: dict[int, OtherMarketOut] = {}
    for outcome, market in rows:
        if outcome.id in typed:
            other = others.setdefault(market.id, OtherMarketOut(label=market.label, outcomes=[]))
            other.outcomes.append(OtherOutcomeOut(outcome_label=outcome.code, prices=_prices_out(typed[outcome.id])))
    return list(others.values())


def _choices_out(db: Session, analysis_version_id: int) -> dict[str, list[list[int]]]:
    n_levels = len(settings.risk_band_starts)
    choices = {name: [[] for _ in range(n_levels)] for name in ("ALL", *(f.value for f in MarketFamily))}
    rows = db.execute(
        select(RiskSelection.family, RiskSelection.risk_level, Prediction.market_outcome_id)
        .join(Prediction, Prediction.id == RiskSelection.prediction_id)
        .where(RiskSelection.analysis_version_id == analysis_version_id)
        .order_by(RiskSelection.rank)
    )
    for family, risk_level, outcome_id in rows:
        choices[family.value if family else "ALL"][risk_level - 1].append(outcome_id)
    return choices


def _match_summary(db: Session, match: Match, has_analysis: bool) -> MatchSummaryOut:
    from app.models.core import Competition, Season

    season = db.get(Season, match.season_id)
    competition = db.get(Competition, season.competition_id)
    return MatchSummaryOut(
        id=match.id,
        competition_code=competition.code,
        kickoff_utc=match.kickoff_utc,
        home_team=match.home_team.name,
        away_team=match.away_team.name,
        status=match.status.value if hasattr(match.status, "value") else match.status,
        has_current_analysis=has_analysis,
    )


@router.get("", response_model=list[MatchTableRowOut])
def list_matches_at_risk_level(risk_level: int = 5, db: Session = Depends(get_db)):
    if not 1 <= risk_level <= 10:
        raise HTTPException(400, "risk_level must be between 1 and 10")

    rows = []
    # Join straight to Match/AnalysisVersion instead of scanning every match
    # ever ingested (10 seasons of historical results) and querying each one
    # individually for a current analysis — that was a real N+1 found during
    # this session's performance audit (7733 SQL queries for 18 actual rows
    # against the real dev DB — see CHANGELOG.md). This alone cuts the table
    # scan down to just the matches that actually have a current analysis.
    matches_with_analysis = db.execute(
        select(Match, AnalysisVersion)
        .join(AnalysisVersion, AnalysisVersion.match_id == Match.id)
        # A played match is no longer something to bet on.
        .where(AnalysisVersion.is_current.is_(True), Match.status != MatchStatus.FINISHED)
        .order_by(Match.kickoff_utc)
    ).all()
    for match, analysis_version in matches_with_analysis:
        main_selection = db.scalar(
            select(RiskSelection).where(
                RiskSelection.analysis_version_id == analysis_version.id,
                RiskSelection.family.is_(None),
                RiskSelection.risk_level == risk_level,
                RiskSelection.rank == 1,
            )
        )
        selection = None
        if main_selection is not None:
            prediction = db.get(Prediction, main_selection.prediction_id)
            outcome = db.get(MarketOutcome, prediction.market_outcome_id)
            (selection,) = _selections_out(db, [(prediction, outcome, db.get(Market, outcome.market_id))])
        rows.append(
            MatchTableRowOut(
                id=match.id,
                kickoff_utc=match.kickoff_utc,
                home_team=match.home_team.name,
                away_team=match.away_team.name,
                risk_level=risk_level,
                selection=selection,
            )
        )
    return rows


@router.get("/fixtures", response_model=list[MatchSummaryOut])
def list_fixtures(db: Session = Depends(get_db)):
    """Every match that is not yet `FINISHED` (`SCHEDULED`/`IN_PLAY`) —
    the actual universe of current fixtures this pre-match engine can
    analyze, regardless of whether an analysis has ever been run for them.

    This is what the frontend's "AGGIORNA ANALISI" button fetches to build
    the `match_ids` it sends to `POST /matches/analyze-batch`. Deriving that
    list from `GET /matches?risk_level=N` instead (the previous, buggy
    behavior — see CHANGELOG.md) only returns matches that ALREADY have a
    current `AnalysisVersion`, which is empty before the very first analysis
    ever runs — so the button did nothing on a freshly ingested database.
    Registered before `GET /{match_id}` so the literal path `/fixtures`
    is matched first, not parsed as an (invalid) `match_id`.
    """
    matches = db.scalars(
        select(Match).where(Match.status != MatchStatus.FINISHED).order_by(Match.kickoff_utc)
    ).all()
    current_analysis_match_ids = set(
        db.scalars(select(AnalysisVersion.match_id).where(AnalysisVersion.is_current.is_(True))).all()
    )
    return [_match_summary(db, m, m.id in current_analysis_match_ids) for m in matches]


@router.get("/{match_id}", response_model=MatchDetailOut)
def get_match_detail(match_id: int, db: Session = Depends(get_db)):
    match = db.get(Match, match_id)
    if match is None:
        raise HTTPException(404, "Match not found")

    analysis_version = db.scalar(
        select(AnalysisVersion).where(
            AnalysisVersion.match_id == match_id, AnalysisVersion.is_current.is_(True)
        )
    )
    summary = _match_summary(db, match, analysis_version is not None)
    bands = [
        RiskBandOut(risk_level=level, min_odds=low, max_odds=high)
        for level in range(1, len(settings.risk_band_starts) + 1)
        for low, high in [risk_band(level)]
    ]

    if analysis_version is None:
        return MatchDetailOut(
            **summary.model_dump(),
            analysis_version_id=None,
            computed_at=None,
            bands=bands,
            other_markets=_other_markets_out(db, match, []),
        )

    markets = _markets_out(db, match, analysis_version.id)
    return MatchDetailOut(
        **summary.model_dump(),
        analysis_version_id=analysis_version.id,
        computed_at=analysis_version.computed_at,
        bands=bands,
        markets=markets,
        other_markets=_other_markets_out(db, match, markets),
        choices=_choices_out(db, analysis_version.id),
    )


@router.post("/{match_id}/analyze", response_model=RefreshResultOut)
def analyze_match(match_id: int, db: Session = Depends(get_db)):
    try:
        result = run_analysis_for_match(db, match_id)
    except InsufficientDataError as exc:
        raise HTTPException(422, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    db.commit()
    return RefreshResultOut(
        match_id=match_id,
        analysis_version_id=result.analysis_version_id,
        risk_levels_computed=sum(level.main is not None for level in result.risk_levels),
    )


@router.post("/analyze-batch", response_model=BatchRefreshResultOut)
def analyze_matches_batch(payload: BatchAnalyzeRequest, db: Session = Depends(get_db)):
    """Runs `run_analysis_for_match` for every match in `payload.match_ids`
    (or every match in the DB if omitted) in one request, instead of the
    frontend firing N parallel `/analyze` calls (ROADMAP.md item 10). Each
    match is committed independently: one match's `InsufficientDataError` (an
    expected, per-match condition — e.g. not enough prior history yet) or
    unexpected failure must not roll back or block every other match in the
    same batch, so failures are collected per item rather than raised.
    """
    match_ids = payload.match_ids if payload.match_ids is not None else list(db.scalars(select(Match.id)))
    return analyze_batch(db, match_ids)


def analyze_batch(db: Session, match_ids: list[int], refresh_odds: bool = True) -> BatchRefreshResultOut:
    """See `analyze_matches_batch`. It commits after every match."""
    results: list[BatchRefreshItemOut] = []
    succeeded = insufficient_data = failed = 0
    # Shared across every match in this one request: matches that fall on the
    # exact same (competition, kickoff) reuse the same fitted model instead of
    # refitting from scratch — a real, measured cost (see
    # run_analysis_for_match's model_fit_cache docstring / CHANGELOG.md).
    # Independent of, and unaffected by, the per-match db.rollback() below —
    # fitted models live in this plain dict, not in the DB session.
    model_fit_cache: dict = {}
    # Same reason: the providers keep per-instance state (Betfair's login
    # session, The Odds API's per-league cache) that is lost, and paid for
    # again in requests, if every match builds its own chain.
    odds_provider = analysis_runner.build_default_odds_provider_chain() if refresh_odds else None

    for match_id in match_ids:
        try:
            result = run_analysis_for_match(
                db,
                match_id,
                odds_provider=odds_provider,
                model_fit_cache=model_fit_cache,
                refresh_odds=refresh_odds,
            )
            db.commit()
            succeeded += 1
            results.append(
                BatchRefreshItemOut(
                    match_id=match_id,
                    status="ok",
                    analysis_version_id=result.analysis_version_id,
                    risk_levels_computed=sum(level.main is not None for level in result.risk_levels),
                )
            )
        except InsufficientDataError as exc:
            db.rollback()
            insufficient_data += 1
            results.append(BatchRefreshItemOut(match_id=match_id, status="insufficient_data", error=str(exc)))
        except Exception as exc:  # noqa: BLE001 -- one match's failure must not abort the whole batch
            db.rollback()
            failed += 1
            results.append(BatchRefreshItemOut(match_id=match_id, status="error", error=str(exc)))

    return BatchRefreshResultOut(
        total=len(match_ids),
        succeeded=succeeded,
        insufficient_data=insufficient_data,
        failed=failed,
        results=results,
    )
