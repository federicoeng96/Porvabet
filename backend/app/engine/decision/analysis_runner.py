"""Orchestrates one full "AGGIORNA ANALISI" run for a single match.

This is the only place that ties together: historical data already in the DB ->
the statistical engine -> the decision layer (fair odds/value/risk/selection) ->
persisted AnalysisVersion/Prediction/RiskSelection/Alert rows. It intentionally
knows nothing about HTTP — the FastAPI layer just calls `run_analysis_for_match`
and serializes the result.

No-leakage boundary: the goals model is fit only on FINISHED matches in the same
competition whose kickoff is strictly before the target match's kickoff, and on the
closing odds of those same matches. Corners, cards, fouls and shots too are fit only
on the matches played before.
The target match's own odds are its average pre-match ones, never the closing ones.
"""

import logging
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.backtest.data_loading import load_quotes_by_match
from app.engine.decision.bet_register import best_price
from app.engine.decision.bookmakers import all_bookmakers
from app.engine.decision.count_markets import UNRELIABLE_MARKETS, CountPredictor, load_played
from app.engine.decision.final_probability import (
    REFERENCE_BOOKMAKER,
    GoalProbability,
    goal_probabilities,
    league_goal_probabilities,
)
from app.engine.decision.markets import COUNT_MARKETS, MATCH_RESULT, OVER_UNDER_2_5, Outcome
from app.engine.decision.risk_level import ESTIMATED
from app.engine.decision.selection import (
    Candidate,
    RiskLevelSelection,
    Usual,
    build_candidates,
    build_risk_ladders,
    pairings,
)
from app.engine.decision.typed_prices import last_odds
from app.engine.decision.value import classify_alert, discrepancy_pct
from app.engine.statistical.dixon_coles import DixonColesModel, GoalMatchInput
from app.engine.statistical.market_ratings import (
    OVER_UNDER_BOOKMAKERS,
    MarketRatingsModel,
    active_goals_model,
    implied_goals_from_quotes,
)
from app.ingestion.match_ingestion import ingest_live_odds_quotes
from app.models.enums import AlertLevel, MatchStatus, ModelFamily
from app.models.market import Market, MarketOutcome, OddsQuote
from app.models.match import Match
from app.models.prediction import Alert, AnalysisVersion, ModelVersion, Prediction, RiskSelection
from app.providers.base import build_default_odds_provider_chain
from app.providers.base.odds_provider import OddsProvider

logger = logging.getLogger(__name__)

MIN_TRAINING_MATCHES = 40


class InsufficientDataError(RuntimeError):
    """Raised when there isn't enough prior data to produce a responsible analysis —
    per the brief, better to produce nothing than to fabricate a selection."""


@dataclass(frozen=True)
class AnalysisResult:
    analysis_version_id: int
    risk_levels: list[RiskLevelSelection]  # choosing among all the families


def run_analysis_for_match(
    db: Session,
    match_id: int,
    trigger: str = "manual_refresh",
    odds_provider: OddsProvider | None = None,
    model_fit_cache: dict | None = None,
    refresh_odds: bool = True,
) -> AnalysisResult:
    """`model_fit_cache`, when provided, lets `analyze_batch` share the fitted models
    between the matches of one league that kick off at the same time: they have the same
    past matches, so the fits would be identical. `refresh_odds` False asks nothing to the
    odds services on the network."""
    match = db.get(Match, match_id)
    if match is None:
        raise ValueError(f"Match {match_id} not found")

    # Only for a not-yet-played fixture: a FINISHED match already has real
    # historical closing odds (see ingest_historical_match) and no live
    # market exists for it anymore, so skip this for every backtest/history
    # match — which is also what keeps this a no-op (no network call at all)
    # for the large majority of calls in this codebase's test suite.
    if refresh_odds and match.status != MatchStatus.FINISHED:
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

    cache = {} if model_fit_cache is None else model_fit_cache
    as_of = match.kickoff_utc.date()
    cache_key = (competition_id, match.kickoff_utc)
    if cache_key in cache:
        model, usual, counts = cache[cache_key]
    else:
        model = active_goals_model()
        if isinstance(model, MarketRatingsModel):
            oldest = model.oldest_useful_odds(as_of)
            training_matches = _with_market_goals(db, training_matches, oldest)
        model.fit([goals for _, goals in training_matches], as_of=as_of)
        league = pairings([(m.match_date, m.home_team, m.away_team) for _, m in training_matches])
        usual = {o: Usual.among(p) for o, p in league_goal_probabilities(model, *league).items()}
        # Upcoming matches share the past ones, whatever their kickoff.
        played_key = ("played", competition_id, len(training_matches))
        if played_key not in cache:
            cache[played_key] = load_played(db, competition_id, match.kickoff_utc)
        counts = CountPredictor(cache[played_key], as_of)
        cache[cache_key] = model, usual, counts

    home_name, away_name = match.home_team.name, match.away_team.name
    if home_name not in model.params.teams or away_name not in model.params.teams:
        raise InsufficientDataError(
            f"'{home_name}' or '{away_name}' has no prior match history in this "
            f"competition before {as_of} — cannot fit team strength."
        )

    _mark_previous_versions_superseded(db, match_id)
    analysis_version = AnalysisVersion(
        match_id=match_id,
        computed_at=datetime.now(UTC),
        is_current=True,
        trigger=trigger,
    )
    db.add(analysis_version)
    db.flush()

    prediction_rows = _persist_predictions(db, match, competition_id, model, usual, counts, analysis_version)
    candidates = [c for c, _ in prediction_rows.values() if c.market not in UNRELIABLE_MARKETS]
    ladders = build_risk_ladders(candidates)
    db.add_all(
        RiskSelection(
            analysis_version_id=analysis_version.id,
            family=family,
            risk_level=level.risk_level,
            rank=rank,
            prediction_id=prediction_rows[pick.market, pick.code][1].id,
            rationale=_rationale(pick, match),
        )
        for family, ladder in ladders.items()
        for level in ladder
        for rank, pick in enumerate(level.picks, start=1)
    )
    db.flush()
    return AnalysisResult(analysis_version_id=analysis_version.id, risk_levels=ladders[None])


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


def _get_or_create_model_version(
    db: Session, competition_id: int, family: ModelFamily, name: str, categories: str, cutoff: date, notes: str
) -> ModelVersion:
    version_label = f"{name}-{cutoff.isoformat()}"
    version = db.scalar(
        select(ModelVersion).where(
            ModelVersion.competition_id == competition_id, ModelVersion.version_label == version_label
        )
    )
    if version is None:
        version = ModelVersion(
            family=family,
            market_category=categories,
            competition_id=competition_id,
            version_label=version_label,
            trained_at=datetime.now(UTC),
            training_data_cutoff=datetime.combine(cutoff, datetime.min.time(), tzinfo=UTC),
            notes=notes,
        )
        db.add(version)
        db.flush()
    return version


def outcome_rows(db: Session, match: Match, outcomes: Iterable[Outcome]) -> dict[Outcome, MarketOutcome]:
    """The database row of each outcome of this match, created when missing."""
    team_ids = {None: None, "HOME": match.home_team_id, "AWAY": match.away_team_id}
    markets = {(m.category, m.line, m.team_id): m for m in db.scalars(select(Market).where(Market.match_id == match.id))}
    known = db.scalars(select(MarketOutcome).where(MarketOutcome.market_id.in_([m.id for m in markets.values()])))
    rows = {(row.market_id, row.code): row for row in known}

    wanted = {(o[0], o[0].category, o[0].line, team_ids[o[0].team]): None for o in outcomes}
    for market, *key in wanted:
        label = market.label(match.home_team.name, match.away_team.name)
        row = markets.get(tuple(key))
        if row is None:
            category, line, team_id = key
            row = markets[tuple(key)] = Market(match_id=match.id, category=category, line=line, team_id=team_id)
            db.add(row)
        row.label = label
    db.flush()

    out = {}
    for market, code in outcomes:
        market_id = markets[market.category, market.line, team_ids[market.team]].id
        if (market_id, code) not in rows:
            rows[market_id, code] = MarketOutcome(market_id=market_id, code=code, label=code)
            db.add(rows[market_id, code])
        out[market, code] = rows[market_id, code]
    db.flush()
    return out


def _average_odds(db: Session, outcomes: dict[Outcome, MarketOutcome]) -> dict[Outcome, float]:
    """Latest average odds. The closing average has its own name and is never read here."""
    by_id = {outcomes[market, code].id: (market, code) for market in (MATCH_RESULT, OVER_UNDER_2_5) for code in market.codes}
    quotes = db.scalars(
        select(OddsQuote)
        .where(OddsQuote.market_outcome_id.in_(by_id), OddsQuote.bookmaker == REFERENCE_BOOKMAKER)
        .order_by(OddsQuote.captured_at)
    )
    return {by_id[q.market_outcome_id]: q.decimal_odds for q in quotes}


def _persist_predictions(
    db: Session,
    match: Match,
    competition_id: int,
    model: DixonColesModel,
    usual_goals: dict[Outcome, Usual],
    count_predictor: CountPredictor,
    analysis_version: AnalysisVersion,
) -> dict[Outcome, tuple[Candidate, Prediction]]:
    """One prediction for every outcome of every market, with the odds that decide its
    risk level."""
    home_name, away_name = match.home_team.name, match.away_team.name
    counts = count_predictor.predict(home_name, away_name)
    outcomes = outcome_rows(db, match, [*usual_goals, *counts])
    average_odds = _average_odds(db, outcomes)
    typed = last_odds(db, [outcome.id for outcome in outcomes.values()])
    goals = goal_probabilities(model.score_matrix(home_name, away_name), average_odds)
    probabilities = {o: p.final for o, p in goals.items()} | {o: c.probability for o, c in counts.items()}
    for outcome, row in outcomes.items():
        for price in typed.get(row.id, []):
            if price.final_probability is None:  # imported before the first analysis
                price.final_probability = probabilities[outcome]
                price.market_probability = goals[outcome].market if outcome in goals else None
    names = {b.id: b.name for b in all_bookmakers(db)}
    best = {o: best_price(typed.get(row.id, []), probabilities[o]) for o, row in outcomes.items()}
    candidates = build_candidates(
        probabilities,
        average_odds,
        # The user's own prices decide the level and the value, never the probability.
        {o: (price.decimal_odds, names[price.bookmaker_id]) for o, price in best.items() if price},
        # Nothing to compare corners, cards, fouls and shots with.
        {o: p.market is not None for o, p in goals.items()} | dict.fromkeys(counts, False),
        usual_goals | {o: c.usual for o, c in counts.items()},
    )

    params = model.params
    goals_version = _get_or_create_model_version(
        db,
        competition_id,
        ModelFamily.DIXON_COLES_POISSON,
        "market_ratings" if isinstance(model, MarketRatingsModel) else "dixon_coles",
        "MATCH_RESULT,TOTAL_GOALS",
        params.training_cutoff,
        f"xi={model.xi}, n_matches={params.n_matches}, home_adv={params.home_advantage:.3f}, rho={params.rho:.3f}",
    )
    counts_version = _get_or_create_model_version(
        db,
        competition_id,
        ModelFamily.POISSON_COUNT_MODEL,
        "count_ratings",
        ",".join(dict.fromkeys(m.category.value for m in COUNT_MARKETS)),
        match.kickoff_utc.date(),
        ", ".join(f"{category.value}: {r.n_matches}" for category, r in count_predictor.ratings.items()),
    )

    rows: dict[Outcome, tuple[Candidate, Prediction]] = {}
    for candidate in candidates:
        outcome = (candidate.market, candidate.code)
        n_matches = counts[outcome].n_matches if outcome in counts else params.n_matches
        confidence = min(n_matches, 300) / 300
        rows[outcome] = candidate, Prediction(
            analysis_version_id=analysis_version.id,
            market_outcome_id=outcomes[outcome].id,
            model_version_id=(counts_version if outcome in counts else goals_version).id,
            probability=candidate.probability,
            model_probability=goals[outcome].model if outcome in goals else candidate.probability,
            market_probability=goals[outcome].market if outcome in goals else None,
            usual_probability=candidate.usual.mean,
            fair_odds=1.0 / candidate.probability,
            bookmaker_odds=candidate.odds,
            bookmaker_name=candidate.odds_source,
            typical_odds=average_odds.get(outcome, candidate.typical_odds),
            typical_source=REFERENCE_BOOKMAKER if outcome in average_odds else ESTIMATED,
            value=candidate.value,
            uncertainty=1.0 - confidence,
            confidence=confidence,
        )
    db.add_all(prediction for _, prediction in rows.values())
    db.flush()
    for market in (MATCH_RESULT, OVER_UNDER_2_5):
        for code in market.codes:
            _add_alert(db, rows[market, code][1], goals[market, code], f"{market.label('', '')} {code}")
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
    return (
        f"{label} {pick.code}: probabilità {pick.probability:.1%} (di solito {pick.usual.mean:.1%}), "
        f"quota {pick.odds:.2f} ({pick.odds_source}), {value}."
    )


def _mark_previous_versions_superseded(db: Session, match_id: int) -> None:
    db.query(AnalysisVersion).filter(
        AnalysisVersion.match_id == match_id, AnalysisVersion.is_current.is_(True)
    ).update({"is_current": False})
