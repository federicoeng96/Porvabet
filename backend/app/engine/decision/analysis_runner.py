"""Orchestrates one full "AGGIORNA ANALISI" run for a single match.

This is the only place that ties together: historical data already in the DB ->
the statistical engine -> the decision layer (fair odds/value/risk/selection) ->
persisted AnalysisVersion/Prediction/RiskSelection/Alert rows. It intentionally
knows nothing about HTTP — the FastAPI layer just calls `run_analysis_for_match`
and serializes the result.

No-leakage boundary: the goals model is fit only on FINISHED matches in the same
competition whose kickoff is strictly before the target match's kickoff, and on the
closing odds of those same matches.
The target match's own odds are its average pre-match ones, never the closing ones.
"""

import logging
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.backtest.data_loading import load_quotes_by_match
from app.engine.decision.bet_register import last_odds
from app.engine.decision.count_market_estimates import (
    CountMarketEstimate,
    compute_count_market_estimates,
)
from app.engine.decision.final_probability import (
    REFERENCE_BOOKMAKER,
    GoalProbability,
    goal_probabilities,
)
from app.engine.decision.goal_markets import GOAL_MARKETS, MATCH_RESULT, OVER_UNDER_2_5, Outcome
from app.engine.decision.selection import (
    Candidate,
    RiskLevelSelection,
    build_candidates,
    build_risk_ladder,
)
from app.engine.decision.value import classify_alert, discrepancy_pct
from app.engine.statistical.dixon_coles import DixonColesModel, GoalMatchInput
from app.engine.statistical.market_ratings import (
    OVER_UNDER_BOOKMAKERS,
    MarketRatingsModel,
    active_goals_model,
    implied_goals_from_quotes,
)
from app.ingestion.match_ingestion import (
    get_or_create_market,
    get_or_create_outcome,
    ingest_live_odds_quotes,
)
from app.models.enums import AlertLevel, MarketCategory, MatchStatus, ModelFamily
from app.models.market import MarketOutcome, OddsQuote
from app.models.match import Match
from app.models.prediction import Alert, AnalysisVersion, ModelVersion, Prediction, RiskSelection
from app.providers.base import build_default_odds_provider_chain
from app.providers.base.odds_provider import OddsProvider

logger = logging.getLogger(__name__)

COUNT_MARKET_LABELS = {
    "CORNERS": "Over/Under corner totali",
    "CARDS": "Over/Under cartellini totali",
    "FOULS": "Over/Under falli totali",
}
MIN_TRAINING_MATCHES = 40


class InsufficientDataError(RuntimeError):
    """Raised when there isn't enough prior data to produce a responsible analysis —
    per the brief, better to produce nothing than to fabricate a selection."""


@dataclass(frozen=True)
class AnalysisResult:
    analysis_version_id: int
    risk_levels: list[RiskLevelSelection]
    count_market_estimates_computed: int  # CORNERS/CARDS/FOULS: probability-only, no odds — see count_market_estimates.py


def run_analysis_for_match(
    db: Session,
    match_id: int,
    trigger: str = "manual_refresh",
    odds_provider: OddsProvider | None = None,
    model_fit_cache: dict | None = None,
) -> AnalysisResult:
    """`model_fit_cache`, when provided, lets `analyze_matches_batch` share one
    fitted DixonColesModel/count-market fit across every match in the batch
    that has the exact same (competition_id, kickoff_utc) — i.e. shares a
    kickoff slot, a common real-world case (several fixtures kick off at the
    same time). Refitting per match was measured at ~2.2s (goals model) +
    ~3.7s (corners+cards) against this project's real 10-season dataset — a
    real, significant cost for a batch of many real fixtures (see
    CHANGELOG.md's performance-audit entry). Left as `None` (no caching, fit
    fresh every call) for the single-match `/analyze` endpoint and every
    existing test, so this is purely additive: identical behavior unless a
    caller opts in. Keying on the exact kickoff timestamp (not just the date)
    is what keeps this always correct — two matches only share a cache entry
    when `_load_training_matches`/`_load_count_training_matches` would
    deterministically produce the exact same training set for both."""
    match = db.get(Match, match_id)
    if match is None:
        raise ValueError(f"Match {match_id} not found")

    # Only for a not-yet-played fixture: a FINISHED match already has real
    # historical closing odds (see ingest_historical_match) and no live
    # market exists for it anymore, so skip this for every backtest/history
    # match — which is also what keeps this a no-op (no network call at all)
    # for the large majority of calls in this codebase's test suite.
    if match.status != MatchStatus.FINISHED:
        provider = odds_provider if odds_provider is not None else build_default_odds_provider_chain()
        _refresh_live_odds_for_match(db, match, provider)

    from app.models.core import Season

    competition_id = db.get(Season, match.season_id).competition_id

    training_matches = _load_training_matches(db, match)
    if len(training_matches) < MIN_TRAINING_MATCHES:
        raise InsufficientDataError(
            f"Only {len(training_matches)} prior finished matches available for this "
            f"competition (need >= {MIN_TRAINING_MATCHES}); refusing to fabricate a "
            f"prediction from insufficient history."
        )

    goals_cache_key = ("goals", competition_id, match.kickoff_utc)
    if model_fit_cache is not None and goals_cache_key in model_fit_cache:
        model = model_fit_cache[goals_cache_key]
    else:
        model = active_goals_model()
        if isinstance(model, MarketRatingsModel):
            oldest = model.oldest_useful_odds(match.kickoff_utc.date())
            training_matches = _with_market_goals(db, training_matches, oldest)
        model.fit([goals for _, goals in training_matches], as_of=match.kickoff_utc.date())
        if model_fit_cache is not None:
            model_fit_cache[goals_cache_key] = model

    model_version = _get_or_create_model_version(db, match, model)

    home_name, away_name = match.home_team.name, match.away_team.name
    if home_name not in model.params.teams or away_name not in model.params.teams:
        raise InsufficientDataError(
            f"'{home_name}' or '{away_name}' has no prior match history in this "
            f"competition before {match.kickoff_utc.date()} — cannot fit team strength."
        )

    train_n = len(training_matches)
    uncertainty = max(0.0, 1.0 - min(train_n, 300) / 300)

    _mark_previous_versions_superseded(db, match_id)
    analysis_version = AnalysisVersion(
        match_id=match_id,
        computed_at=datetime.now(UTC),
        is_current=True,
        trigger=trigger,
    )
    db.add(analysis_version)
    db.flush()

    prediction_rows = _persist_goal_predictions(db, match, model, model_version, analysis_version, uncertainty)
    ladder = build_risk_ladder([candidate for candidate, _ in prediction_rows.values()])
    for level in ladder:
        picks = [level.main, *level.alternatives] if level.main else []
        for rank, pick in enumerate(picks, start=1):
            db.add(
                RiskSelection(
                    analysis_version_id=analysis_version.id,
                    risk_level=level.risk_level,
                    rank=rank,
                    prediction_id=prediction_rows[pick.market, pick.code][1].id,
                    rationale=_rationale(pick, match),
                )
            )

    count_estimates = compute_count_market_estimates(db, match, model_fit_cache=model_fit_cache)
    for estimate in count_estimates:
        count_model_version = _get_or_create_count_model_version(db, match, estimate)
        _persist_count_market_estimate(db, match, count_model_version, analysis_version, estimate)

    db.flush()
    return AnalysisResult(
        analysis_version_id=analysis_version.id,
        risk_levels=ladder,
        count_market_estimates_computed=len(count_estimates),
    )


def _refresh_live_odds_for_match(db: Session, match: Match, odds_provider: OddsProvider) -> int:
    """Fetches current odds for `match` from `odds_provider` (e.g. the
    Betfair-Exchange-first chain from `build_default_odds_provider_chain`)
    and persists them as new OddsQuote rows via `ingest_live_odds_quotes`.

    Never raises and never fabricates: if the provider is unavailable (no
    credentials configured) or the fetch itself fails (network down,
    unexpected response), this logs and returns 0 — the rest of the analysis
    then proceeds using whatever OddsQuote rows already exist.
    """
    if not odds_provider.is_available():
        return 0
    try:
        records = odds_provider.get_odds_for_match(
            match.home_team.name, match.away_team.name, match.kickoff_utc.isoformat()
        )
    except Exception:
        logger.exception(
            "Live odds refresh failed for match %s (%s vs %s) — continuing with "
            "whatever OddsQuote rows already exist.",
            match.id,
            match.home_team.name,
            match.away_team.name,
        )
        return 0
    return ingest_live_odds_quotes(db, match, records)


def _get_or_create_count_model_version(
    db: Session, match: Match, estimate: CountMarketEstimate
) -> ModelVersion:
    """Separate ModelVersion per count market (CORNERS/CARDS/FOULS have independently
    fitted attack/defense ratings) — never reuses the Dixon-Coles ModelVersion,
    which would misrepresent which model actually produced the prediction."""
    from app.models.core import Season

    season = db.get(Season, match.season_id)
    version_label = (
        f"poisson_count-{estimate.market_category}-{match.kickoff_utc.date().isoformat()}"
    )
    existing = db.scalar(
        select(ModelVersion).where(
            ModelVersion.competition_id == season.competition_id,
            ModelVersion.version_label == version_label,
        )
    )
    if existing:
        return existing
    mv = ModelVersion(
        family=ModelFamily.POISSON_COUNT_MODEL,
        market_category=estimate.market_category,
        competition_id=season.competition_id,
        version_label=version_label,
        trained_at=datetime.now(UTC),
        training_data_cutoff=datetime.combine(
            match.kickoff_utc.date(), datetime.min.time(), tzinfo=UTC
        ),
        notes=f"n_training_matches={estimate.n_training_matches}, line={estimate.line}",
    )
    db.add(mv)
    db.flush()
    return mv


def _persist_count_market_estimate(
    db: Session,
    match: Match,
    model_version: ModelVersion,
    analysis_version: AnalysisVersion,
    estimate: CountMarketEstimate,
) -> None:
    """Persists a CORNERS/CARDS/FOULS probability estimate as a Prediction with
    `bookmaker_odds=None` / `value=None` — deliberately never given a
    `Candidate`/RiskSelection, since those require a real price (see
    count_market_estimates.py docstring)."""
    category = MarketCategory[estimate.market_category]
    market = get_or_create_market(
        db, match, category, COUNT_MARKET_LABELS[estimate.market_category], line=estimate.line
    )
    outcomes = {
        code: get_or_create_outcome(db, market, code, f"{code.title()} {estimate.line}")
        for code in ("OVER", "UNDER")
    }

    uncertainty = max(0.0, 1.0 - min(estimate.n_training_matches, 300) / 300)
    for code, probability in (("OVER", estimate.probability_over), ("UNDER", estimate.probability_under)):
        db.add(
            Prediction(
                analysis_version_id=analysis_version.id,
                market_outcome_id=outcomes[code].id,
                model_version_id=model_version.id,
                probability=probability,
                model_probability=probability,
                fair_odds=1.0 / probability,
                bookmaker_odds=None,
                bookmaker_name=None,
                value=None,
                uncertainty=uncertainty,
                confidence=1.0 - uncertainty,
            )
        )


def _load_training_matches(db: Session, match: Match) -> list[tuple[int, GoalMatchInput]]:
    """(match id, goals) of every match of this competition played before `match`."""
    from app.models.core import Season

    season = db.get(Season, match.season_id)
    prior = db.scalars(
        select(Match)
        .join(Season, Match.season_id == Season.id)
        .where(
            Season.competition_id == season.competition_id,
            Match.status == MatchStatus.FINISHED,
            Match.kickoff_utc < match.kickoff_utc,
            Match.home_goals_ft.is_not(None),
        )
    ).all()
    return [
        (
            m.id,
            GoalMatchInput(
                home_team=m.home_team.name,
                away_team=m.away_team.name,
                home_goals=m.home_goals_ft,
                away_goals=m.away_goals_ft,
                match_date=m.kickoff_utc.date(),
            ),
        )
        for m in prior
    ]


def _with_market_goals(
    db: Session, training_matches: list[tuple[int, GoalMatchInput]], oldest: date
) -> list[tuple[int, GoalMatchInput]]:
    """Adds what the closing odds of each past match since `oldest` implied. The
    match being analysed is not in this list, so its own odds never get here."""
    recent = [(match_id, goals) for match_id, goals in training_matches if goals.match_date >= oldest]
    quotes = load_quotes_by_match(db, [match_id for match_id, _ in recent], OVER_UNDER_BOOKMAKERS)
    implied = implied_goals_from_quotes([(goals.match_date, *quotes[match_id]) for match_id, goals in recent])
    by_id = {match_id: value for (match_id, _), value in zip(recent, implied, strict=True)}
    return [
        (match_id, replace(goals, market_goals=by_id.get(match_id))) for match_id, goals in training_matches
    ]


def _get_or_create_model_version(db: Session, match: Match, model: DixonColesModel) -> ModelVersion:
    from app.models.core import Season

    season = db.get(Season, match.season_id)
    name = "market_ratings" if isinstance(model, MarketRatingsModel) else "dixon_coles"
    version_label = f"{name}-{model.params.training_cutoff.isoformat()}"
    existing = db.scalar(
        select(ModelVersion).where(
            ModelVersion.competition_id == season.competition_id,
            ModelVersion.version_label == version_label,
        )
    )
    if existing:
        return existing
    mv = ModelVersion(
        family=ModelFamily.DIXON_COLES_POISSON,
        market_category="MATCH_RESULT,TOTAL_GOALS",
        competition_id=season.competition_id,
        version_label=version_label,
        trained_at=model.params.fitted_at,
        training_data_cutoff=datetime.combine(
            model.params.training_cutoff, datetime.min.time(), tzinfo=UTC
        ),
        notes=f"xi={model.xi}, n_matches={model.params.n_matches}, home_adv={model.params.home_advantage:.3f}, rho={model.params.rho:.3f}",
    )
    db.add(mv)
    db.flush()
    return mv


def _average_odds(db: Session, outcomes: dict[Outcome, MarketOutcome]) -> dict[Outcome, float]:
    """Latest average odds. The closing average has its own name and is never read here."""
    by_id = {outcomes[market, code].id: (market, code) for market in (MATCH_RESULT, OVER_UNDER_2_5) for code in market.codes}
    quotes = db.scalars(
        select(OddsQuote)
        .where(OddsQuote.market_outcome_id.in_(by_id), OddsQuote.bookmaker == REFERENCE_BOOKMAKER)
        .order_by(OddsQuote.captured_at)
    )
    return {by_id[q.market_outcome_id]: q.decimal_odds for q in quotes}


def _persist_goal_predictions(
    db: Session,
    match: Match,
    model: DixonColesModel,
    model_version: ModelVersion,
    analysis_version: AnalysisVersion,
    uncertainty: float,
) -> dict[Outcome, tuple[Candidate, Prediction]]:
    """One prediction for every outcome of every goals market, with the odds that
    decide its risk level."""
    home_name, away_name = match.home_team.name, match.away_team.name
    team_ids = {None: None, "HOME": match.home_team_id, "AWAY": match.away_team_id}
    outcomes: dict[Outcome, MarketOutcome] = {}
    for market in GOAL_MARKETS:
        row = get_or_create_market(
            db, match, market.category, market.label(home_name, away_name), market.line, team_ids[market.team]
        )
        for code in market.codes:
            outcomes[market, code] = get_or_create_outcome(db, row, code, code)

    average_odds = _average_odds(db, outcomes)
    typed = last_odds(db, [outcome.id for outcome in outcomes.values()])
    probabilities = goal_probabilities(model.score_matrix(home_name, away_name), average_odds)
    candidates = build_candidates(
        {o: p.final for o, p in probabilities.items()},
        average_odds,
        # The user's own prices decide the level and the value, never the probability.
        {o: typed[row.id].decimal_odds for o, row in outcomes.items() if row.id in typed},
        {o: p.market is not None for o, p in probabilities.items()},
    )

    rows: dict[Outcome, tuple[Candidate, Prediction]] = {}
    for candidate in candidates:
        outcome = (candidate.market, candidate.code)
        rows[outcome] = candidate, Prediction(
            analysis_version_id=analysis_version.id,
            market_outcome_id=outcomes[outcome].id,
            model_version_id=model_version.id,
            probability=candidate.probability,
            model_probability=probabilities[outcome].model,
            market_probability=probabilities[outcome].market,
            fair_odds=1.0 / candidate.probability,
            bookmaker_odds=candidate.odds,
            bookmaker_name=candidate.odds_source,
            value=candidate.value,
            uncertainty=uncertainty,
            confidence=1.0 - uncertainty,
        )
    db.add_all(prediction for _, prediction in rows.values())
    db.flush()
    for market in (MATCH_RESULT, OVER_UNDER_2_5):
        for code in market.codes:
            _add_alert(db, rows[market, code][1], probabilities[market, code], f"{market.label('', '')} {code}")
    return rows


def _add_alert(db: Session, prediction: Prediction, probability: GoalProbability, name: str) -> None:
    """Only where the market has its own odds: the other markets are read from these."""
    if probability.market is None:
        return
    discrepancy = discrepancy_pct(probability.model, 1.0 / probability.market)
    level = classify_alert(discrepancy)
    if level == AlertLevel.NONE:
        return
    db.add(
        Alert(
            prediction_id=prediction.id,
            level=level,
            discrepancy_pct=discrepancy,
            explanation=(
                f"{name}: per il modello {probability.model:.1%}, "
                f"per il mercato senza margine {probability.market:.1%}."
            ),
        )
    )


def _rationale(pick: Candidate, match: Match) -> str:
    label = pick.market.label(match.home_team.name, match.away_team.name)
    value = f"value {pick.value:+.1%}" if pick.value is not None else "value non calcolabile"
    return f"{label} {pick.code}: probabilità {pick.probability:.1%}, quota {pick.odds:.2f} ({pick.odds_source}), {value}."


def _mark_previous_versions_superseded(db: Session, match_id: int) -> None:
    db.query(AnalysisVersion).filter(
        AnalysisVersion.match_id == match_id, AnalysisVersion.is_current.is_(True)
    ).update({"is_current": False})
