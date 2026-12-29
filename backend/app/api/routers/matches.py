from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.engine.decision import analysis_runner
from app.engine.decision.analysis_runner import InsufficientDataError, run_analysis_for_match
from app.engine.decision.bet_register import last_odds
from app.engine.decision.count_market_estimates import NO_ODDS_NOTE
from app.models.enums import MatchStatus
from app.models.market import Market, MarketOutcome
from app.models.match import Match
from app.models.prediction import Alert, AnalysisVersion, Prediction, RiskSelection
from app.schemas.analysis import (
    AlertOut,
    BatchAnalyzeRequest,
    BatchRefreshItemOut,
    BatchRefreshResultOut,
    MatchDetailOut,
    MatchSummaryOut,
    MatchTableRowOut,
    NoOddsEstimateOut,
    RefreshResultOut,
    RiskLevelOut,
    SelectionOut,
)

router = APIRouter(prefix="/matches", tags=["matches"])


def _selection_out(db: Session, prediction: Prediction, rationale: str) -> SelectionOut:
    outcome = db.get(MarketOutcome, prediction.market_outcome_id)
    market = db.get(Market, outcome.market_id)
    alert = db.scalar(select(Alert).where(Alert.prediction_id == prediction.id))
    category = market.category.value if hasattr(market.category, "value") else market.category
    # Analyses made before the market reference existed have none: nothing to verify.
    verified = prediction.market_probability is not None
    eplay24 = last_odds(db, [outcome.id]).get(outcome.id)
    return SelectionOut(
        market_outcome_id=outcome.id,
        eplay24_odds=eplay24.decimal_odds if eplay24 else None,
        eplay24_entered_at=eplay24.entered_at if eplay24 else None,
        market_category=category,
        market_label=market.label,
        outcome_label=outcome.code,
        probability=prediction.probability,
        bookmaker_odds=prediction.bookmaker_odds,
        bookmaker_name=prediction.bookmaker_name,
        fair_odds=prediction.fair_odds,
        model_probability=prediction.model_probability,
        market_probability=prediction.market_probability,
        value=prediction.value if verified else None,
        uncertainty=prediction.uncertainty,
        confidence=prediction.confidence,
        rationale=rationale,
        alert=(
            AlertOut(
                level=alert.level.value if hasattr(alert.level, "value") else alert.level,
                discrepancy_pct=alert.discrepancy_pct,
                explanation=alert.explanation,
            )
            if alert and verified
            else None
        ),
    )


def _no_odds_estimates_out(db: Session, analysis_version_id: int) -> list[NoOddsEstimateOut]:
    """Every Prediction row with `bookmaker_odds=None` that is NOT already shown
    inside the risk ladder (`RiskLevelOut`/`SelectionOut`) — today that means
    CORNERS/CARDS only (`_persist_count_market_estimate`; no odds source
    integrated for these markets at all, and they never enter the ladder).
    MATCH_RESULT/TOTAL_GOALS outcomes without a quote are excluded here even
    though they too have `bookmaker_odds=None`: since
    `analysis_runner._build_candidates_and_predictions` now always builds a
    Candidate for them (n/d or not — see VERIFICATION_LOG.md), they already
    appear in `risk_levels` with `bookmaker_odds`/`value` = None, and listing
    them again here would just duplicate the same row in two places."""
    already_in_ladder = set(
        db.scalars(
            select(RiskSelection.prediction_id).where(
                RiskSelection.analysis_version_id == analysis_version_id
            )
        ).all()
    )
    predictions = db.scalars(
        select(Prediction).where(
            Prediction.analysis_version_id == analysis_version_id,
            Prediction.bookmaker_odds.is_(None),
            Prediction.id.not_in(already_in_ladder),
        )
    ).all()

    out = []
    for pred in predictions:
        outcome = db.get(MarketOutcome, pred.market_outcome_id)
        market = db.get(Market, outcome.market_id)
        category = market.category.value if hasattr(market.category, "value") else market.category
        out.append(
            NoOddsEstimateOut(
                market_category=category,
                market_label=market.label,
                outcome_label=outcome.code,
                line=market.line,
                probability=pred.probability,
                fair_odds=pred.fair_odds,
                note=NO_ODDS_NOTE,
            )
        )
    return out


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
                RiskSelection.risk_level == risk_level,
                RiskSelection.rank == 1,
            )
        )
        if main_selection is None:
            continue
        prediction = db.get(Prediction, main_selection.prediction_id)
        selection = _selection_out(db, prediction, main_selection.rationale)
        info = f"Risk {risk_level} · {selection.market_label} {selection.outcome_label}"
        rows.append(
            MatchTableRowOut(
                id=match.id,
                kickoff_utc=match.kickoff_utc,
                home_team=match.home_team.name,
                away_team=match.away_team.name,
                risk_level=risk_level,
                selection=selection,
                info=info,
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

    if analysis_version is None:
        return MatchDetailOut(
            **summary.model_dump(), analysis_version_id=None, computed_at=None, risk_levels=[]
        )

    risk_levels_out = []
    for level in range(1, 11):
        selections = db.scalars(
            select(RiskSelection)
            .where(
                RiskSelection.analysis_version_id == analysis_version.id,
                RiskSelection.risk_level == level,
            )
            .order_by(RiskSelection.rank)
        ).all()
        if not selections:
            continue
        main = next(s for s in selections if s.rank == 1)
        alts = [s for s in selections if s.rank != 1]
        risk_levels_out.append(
            RiskLevelOut(
                risk_level=level,
                main=_selection_out(db, db.get(Prediction, main.prediction_id), main.rationale),
                alternatives=[
                    _selection_out(db, db.get(Prediction, a.prediction_id), a.rationale) for a in alts
                ],
            )
        )

    return MatchDetailOut(
        **summary.model_dump(),
        analysis_version_id=analysis_version.id,
        computed_at=analysis_version.computed_at,
        risk_levels=risk_levels_out,
        additional_estimates=_no_odds_estimates_out(db, analysis_version.id),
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
        risk_levels_computed=len(result.risk_levels),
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
    if payload.match_ids is not None:
        match_ids = payload.match_ids
    else:
        match_ids = list(db.scalars(select(Match.id)).all())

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
    odds_provider = analysis_runner.build_default_odds_provider_chain()

    for match_id in match_ids:
        try:
            result = run_analysis_for_match(
                db, match_id, odds_provider=odds_provider, model_fit_cache=model_fit_cache
            )
            db.commit()
            succeeded += 1
            results.append(
                BatchRefreshItemOut(
                    match_id=match_id,
                    status="ok",
                    analysis_version_id=result.analysis_version_id,
                    risk_levels_computed=len(result.risk_levels),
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
