"""DB-backed tests for the analysis orchestration layer, using a small SYNTHETIC
round-robin of fictional teams (not real fixtures)."""

import random
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.config import settings
from app.engine.decision.analysis_runner import (
    MIN_TRAINING_MATCHES,
    InsufficientDataError,
    run_analysis_for_match,
)
from app.engine.decision.bet_register import save_odds
from app.engine.decision.risk_level import risk_band
from app.ingestion.match_ingestion import (
    get_or_create_competition,
    get_or_create_market,
    get_or_create_season,
    get_or_create_team,
    ingest_historical_match,
)
from app.models.bookmaker import Bookmaker
from app.models.enums import MarketCategory, MarketFamily, MatchStatus
from app.models.market import Market, MarketOutcome, OddsQuote
from app.models.match import Match
from app.models.prediction import Alert, AnalysisVersion, ModelVersion, Prediction, RiskSelection
from app.providers.base.dto import HistoricalMatchRecord, OddsQuoteRecord

SYNTHETIC_TEAMS = ["Synth A", "Synth B", "Synth C", "Synth D"]


def _seed_matches(db_session, n_rounds: int) -> list:
    rng = random.Random(123)
    strength = {t: rng.uniform(0.7, 1.8) for t in SYNTHETIC_TEAMS}
    start = datetime(2024, 8, 1, 15, 0, tzinfo=UTC)
    matches = []
    for round_i in range(n_rounds):
        teams = SYNTHETIC_TEAMS[:]
        rng.shuffle(teams)
        for i in range(0, len(teams), 2):
            home, away = teams[i], teams[i + 1]
            lam, mu = strength[home] * 1.3, strength[away]
            home_goals = min(int(rng.gammavariate(max(lam, 0.1), 1)), 6)
            away_goals = min(int(rng.gammavariate(max(mu, 0.1), 1)), 6)
            kickoff = start + timedelta(days=7 * round_i)
            record = HistoricalMatchRecord(
                competition_code="EPL",
                season_label="2024/2025",
                kickoff_utc=kickoff,
                home_team_name=home,
                away_team_name=away,
                home_goals_ft=home_goals,
                away_goals_ft=away_goals,
                home_goals_ht=None,
                away_goals_ht=None,
                closing_odds_1x2={"Market Average": {"H": 2.0, "D": 3.3, "A": 3.8}},
                closing_odds_over_under_2_5={"Market Average": {"OVER": 1.9, "UNDER": 1.9}},
                external_ref=f"synth:{round_i}:{home}:{away}",
            )
            matches.append(ingest_historical_match(db_session, record))
    db_session.flush()
    return matches


def test_run_analysis_raises_when_insufficient_history(db_session):
    matches = _seed_matches(db_session, n_rounds=3)  # only 6 matches, well under MIN_TRAINING_MATCHES
    with pytest.raises(InsufficientDataError):
        run_analysis_for_match(db_session, matches[-1].id)


def test_run_analysis_produces_full_ladder(db_session):
    n_rounds = (MIN_TRAINING_MATCHES // 2) + 6
    matches = _seed_matches(db_session, n_rounds=n_rounds)
    target = matches[-1]

    result = run_analysis_for_match(db_session, target.id)
    db_session.flush()

    assert len(result.risk_levels) == 10

    analysis_version = db_session.get(AnalysisVersion, result.analysis_version_id)
    assert analysis_version.is_current is True

    selections = db_session.scalars(
        select(RiskSelection).where(RiskSelection.analysis_version_id == analysis_version.id)
    ).all()
    among_all = [s for s in selections if s.family is None]
    assert len(among_all) == sum(len(lvl.picks) for lvl in result.risk_levels)
    assert {s.family for s in selections} == {None, MarketFamily.RESULT, MarketFamily.GOALS}  # no statistics here
    # The odds shown are really in the band of the level they are shown at.
    for s in selections:
        low, high = risk_band(s.risk_level)
        odds = db_session.get(Prediction, s.prediction_id).bookmaker_odds
        assert odds >= low and (high is None or odds < high)


def test_every_goals_market_is_predicted_and_coherent(db_session):
    match = _seed_matches(db_session, n_rounds=(MIN_TRAINING_MATCHES // 2) + 6)[-1]
    p = {key: row.probability for key, row in _predictions(db_session, match).items()}
    assert len(p) == 32  # 1X2, double chance, 6 lines, goal/no goal, 3 lines for each team

    def of(category, code, line=None, team=None):
        return p[category, line, team, code]

    home, draw, away = (of("MATCH_RESULT", c) for c in ("HOME", "DRAW", "AWAY"))
    assert of("DOUBLE_CHANCE", "HOME_DRAW") == pytest.approx(home + draw)
    assert of("DOUBLE_CHANCE", "HOME_AWAY") == pytest.approx(home + away)
    overs = [of("TOTAL_GOALS", "OVER", line) for line in (0.5, 1.5, 2.5, 3.5, 4.5, 5.5)]
    assert overs == sorted(overs, reverse=True)
    # Both teams score only if each of them does.
    assert of("BOTH_TEAMS_TO_SCORE", "YES") < of("TEAM_GOALS", "OVER", 0.5, match.home_team_id)
    assert of("BOTH_TEAMS_TO_SCORE", "YES") < of("TOTAL_GOALS", "OVER", 1.5)


def test_the_best_typed_price_decides_the_level_but_not_the_probability(db_session):
    match = _seed_matches(db_session, n_rounds=(MIN_TRAINING_MATCHES // 2) + 6)[-1]
    before = _predictions(db_session, match)
    match.status = MatchStatus.SCHEDULED
    over = before["TOTAL_GOALS", 1.5, None, "OVER"]
    earlier = match.kickoff_utc - timedelta(hours=1)
    prices = {name: share * over.fair_odds for name, share in (("ePlay24", 0.9), ("Sisal", 0.98), ("Betsson", 5))}
    for bookmaker in db_session.scalars(select(Bookmaker).where(Bookmaker.name.in_(prices))):
        # Betsson's can only be a typo
        save_odds(db_session, over.market_outcome_id, bookmaker.id, prices[bookmaker.name], now=earlier)

    after = _predictions(db_session, match, odds_provider=_FakeLiveOddsProvider())
    assert (over.bookmaker_name, over.value) == ("stimata", None)
    row = after["TOTAL_GOALS", 1.5, None, "OVER"]
    assert (row.bookmaker_name, row.bookmaker_odds) == ("Sisal", prices["Sisal"])
    assert (row.typical_source, row.typical_odds) == ("stimata", over.typical_odds)
    assert row.value == pytest.approx(-0.02)
    assert {k: v.probability for k, v in after.items()} == {k: v.probability for k, v in before.items()}


def _predictions(db_session, match, **kwargs) -> dict:
    """By (category, line, team, outcome)."""
    result = run_analysis_for_match(db_session, match.id, **kwargs)
    rows = db_session.execute(
        select(Market, MarketOutcome.code, Prediction)
        .join(MarketOutcome, MarketOutcome.market_id == Market.id)
        .join(Prediction, Prediction.market_outcome_id == MarketOutcome.id)
        .where(Prediction.analysis_version_id == result.analysis_version_id)
    )
    return {(m.category.value, m.line, m.team_id, code): p for m, code, p in rows}


class _FakeLiveOddsProvider:
    """Minimal OddsProvider double — proves `run_analysis_for_match` actually
    calls whatever provider it's given for a not-yet-played fixture, without
    depending on real Betfair credentials/network."""

    source_key = "fake_live"
    category = None
    bookmaker_name = "FakeLive"

    def __init__(self, records=None, raises: bool = False):
        self._records = records or []
        self._raises = raises
        self.calls = 0

    def is_available(self) -> bool:
        return True

    def get_odds_for_match(self, home_team_name, away_team_name, kickoff_utc_iso):
        self.calls += 1
        if self._raises:
            raise RuntimeError("simulated live odds fetch failure")
        return self._records


def test_run_analysis_fetches_live_odds_for_a_scheduled_fixture(db_session):
    """A not-yet-played match starts with zero Market/OddsQuote rows (unlike
    every match `_seed_matches` creates, which always comes with closing
    odds) — `run_analysis_for_match` must call the given odds provider and
    use what it returns, not just skip the market for lack of any quote."""
    n_rounds = (MIN_TRAINING_MATCHES // 2) + 6
    matches = _seed_matches(db_session, n_rounds=n_rounds)
    last_kickoff = matches[-1].kickoff_utc

    competition = get_or_create_competition(db_session, "EPL")
    season = get_or_create_season(db_session, competition, "2024/2025")
    home = get_or_create_team(db_session, "Synth A")
    away = get_or_create_team(db_session, "Synth B")
    future_match = Match(
        season_id=season.id,
        home_team_id=home.id,
        away_team_id=away.id,
        kickoff_utc=last_kickoff + timedelta(days=7),
        status=MatchStatus.SCHEDULED,
        external_ref="synth:future:live-odds",
    )
    db_session.add(future_match)
    db_session.flush()
    assert db_session.scalars(select(Market).where(Market.match_id == future_match.id)).all() == []

    now = last_kickoff + timedelta(days=6)
    provider = _FakeLiveOddsProvider(
        [
            OddsQuoteRecord("Betfair", "1X2", "HOME", 2.0, now, is_closing=False),
            OddsQuoteRecord("Betfair", "1X2", "DRAW", 3.3, now, is_closing=False),
            OddsQuoteRecord("Betfair", "1X2", "AWAY", 3.8, now, is_closing=False),
        ]
    )

    result = run_analysis_for_match(db_session, future_match.id, odds_provider=provider)
    db_session.flush()

    assert provider.calls == 1
    assert len(result.risk_levels) > 0
    markets = db_session.scalars(select(Market).where(Market.match_id == future_match.id)).all()
    assert any(m.category.value == "MATCH_RESULT" for m in markets)
    odds = db_session.scalars(
        select(OddsQuote)
        .join(MarketOutcome, OddsQuote.market_outcome_id == MarketOutcome.id)
        .join(Market, MarketOutcome.market_id == Market.id)
        .where(Market.match_id == future_match.id)
    ).all()
    assert {o.bookmaker for o in odds} == {"Betfair"}


def test_run_analysis_survives_live_odds_provider_failure(db_session):
    """A provider raising (network down, bad response) must never abort the
    whole analysis: without any price the odds are estimated, and there is
    neither value nor alert."""
    matches = _seed_matches(db_session, n_rounds=(MIN_TRAINING_MATCHES // 2) + 6)
    competition = get_or_create_competition(db_session, "EPL")
    season = get_or_create_season(db_session, competition, "2024/2025")
    future_match = Match(
        season_id=season.id,
        home_team_id=get_or_create_team(db_session, "Synth C").id,
        away_team_id=get_or_create_team(db_session, "Synth D").id,
        kickoff_utc=matches[-1].kickoff_utc + timedelta(days=7),
        status=MatchStatus.SCHEDULED,
        external_ref="synth:future:failing-provider",
    )
    db_session.add(future_match)
    db_session.flush()

    provider = _FakeLiveOddsProvider(raises=True)
    predictions = _predictions(db_session, future_match, odds_provider=provider)
    assert provider.calls == 1
    assert len(predictions) == 32
    for pred in predictions.values():
        assert pred.bookmaker_name == "stimata"
        assert pred.bookmaker_odds < pred.fair_odds
        assert pred.value is None
        assert pred.market_probability is None
    assert db_session.scalars(select(Alert)).all() == []


def test_model_fit_cache_reuses_the_fit_across_matches_sharing_a_kickoff_slot(db_session, monkeypatch):
    """Performance-audit finding (see CHANGELOG.md): refitting Dixon-Coles from
    scratch for every match was measured at ~2.2s against the real 10-season
    dataset. Two matches that kick off at the exact same timestamp in the same
    competition deterministically share the same training set, so
    `model_fit_cache` must fit only once for both, not twice."""
    from app.engine.statistical.market_ratings import MarketRatingsModel

    n_rounds = (MIN_TRAINING_MATCHES // 2) + 6
    matches = _seed_matches(db_session, n_rounds=n_rounds)
    last_kickoff = matches[-1].kickoff_utc
    shared_kickoff = last_kickoff + timedelta(days=7)

    competition = get_or_create_competition(db_session, "EPL")
    season = get_or_create_season(db_session, competition, "2024/2025")
    team_a = get_or_create_team(db_session, "Synth A")
    team_b = get_or_create_team(db_session, "Synth B")
    team_c = get_or_create_team(db_session, "Synth C")
    team_d = get_or_create_team(db_session, "Synth D")
    match_1 = Match(
        season_id=season.id, home_team_id=team_a.id, away_team_id=team_b.id,
        kickoff_utc=shared_kickoff, status=MatchStatus.SCHEDULED,
        external_ref="synth:cache-test:1",
    )
    match_2 = Match(
        season_id=season.id, home_team_id=team_c.id, away_team_id=team_d.id,
        kickoff_utc=shared_kickoff, status=MatchStatus.SCHEDULED,
        external_ref="synth:cache-test:2",
    )
    db_session.add_all([match_1, match_2])
    db_session.flush()

    fit_calls = 0
    original_fit = MarketRatingsModel.fit

    def counting_fit(self, *args, **kwargs):
        nonlocal fit_calls
        fit_calls += 1
        return original_fit(self, *args, **kwargs)

    monkeypatch.setattr(MarketRatingsModel, "fit", counting_fit)

    cache: dict = {}
    result_1 = run_analysis_for_match(db_session, match_1.id, model_fit_cache=cache)
    db_session.flush()
    result_2 = run_analysis_for_match(db_session, match_2.id, model_fit_cache=cache)
    db_session.flush()

    assert fit_calls == 1  # shared, not refit for match_2
    assert len(result_1.risk_levels) == 10
    assert len(result_2.risk_levels) == 10


def test_upcoming_matches_share_the_loading_of_the_past_ones(db_session, monkeypatch):
    """On different days the fits differ, but the matches to learn from are the same."""
    from app.engine.decision import analysis_runner
    from tests.test_matches_api import _NoOpOddsProvider, _seed_matches_with_count_stats

    upcoming = _seed_matches_with_count_stats(db_session, n_rounds=(MIN_TRAINING_MATCHES // 2) + 6)[-1:]
    last = upcoming[0]
    last.status = MatchStatus.SCHEDULED
    last.kickoff_utc += timedelta(days=1)  # after the other matches of its round
    later = Match(
        season_id=last.season_id, home_team_id=last.away_team_id, away_team_id=last.home_team_id,
        kickoff_utc=last.kickoff_utc + timedelta(days=5), status=MatchStatus.SCHEDULED, external_ref="synth:later",
    )  # fmt: skip
    db_session.add(later)
    db_session.flush()
    loads = []
    load_played = analysis_runner.load_played
    monkeypatch.setattr(analysis_runner, "load_played", lambda *args: loads.append(args) or load_played(*args))

    options = {"odds_provider": _NoOpOddsProvider()}
    cache: dict = {}
    _predictions(db_session, last, model_fit_cache=cache, **options)
    shared = _predictions(db_session, later, model_fit_cache=cache, **options)
    assert len(loads) == 1
    alone = _predictions(db_session, later, **options)
    assert ("CORNERS", 9.5, None, "OVER") in alone
    assert {k: p.probability for k, p in shared.items()} == {k: p.probability for k, p in alone.items()}


def test_model_fit_cache_omitted_still_refits_every_time(db_session, monkeypatch):
    """Backward-compatibility guarantee: no cache passed (the single-match
    `/analyze` endpoint's behavior) means every call fits fresh, exactly as
    before this optimization existed."""
    from app.engine.statistical.market_ratings import MarketRatingsModel

    n_rounds = (MIN_TRAINING_MATCHES // 2) + 6
    matches = _seed_matches(db_session, n_rounds=n_rounds)
    last_kickoff = matches[-1].kickoff_utc
    shared_kickoff = last_kickoff + timedelta(days=7)

    competition = get_or_create_competition(db_session, "EPL")
    season = get_or_create_season(db_session, competition, "2024/2025")
    team_a = get_or_create_team(db_session, "Synth A")
    team_b = get_or_create_team(db_session, "Synth B")
    match_1 = Match(
        season_id=season.id, home_team_id=team_a.id, away_team_id=team_b.id,
        kickoff_utc=shared_kickoff, status=MatchStatus.SCHEDULED,
        external_ref="synth:no-cache-test:1",
    )
    db_session.add(match_1)
    db_session.flush()

    fit_calls = 0
    original_fit = MarketRatingsModel.fit

    def counting_fit(self, *args, **kwargs):
        nonlocal fit_calls
        fit_calls += 1
        return original_fit(self, *args, **kwargs)

    monkeypatch.setattr(MarketRatingsModel, "fit", counting_fit)

    run_analysis_for_match(db_session, match_1.id)  # no model_fit_cache passed
    db_session.flush()

    assert fit_calls == 1


def test_rerunning_analysis_supersedes_previous_version(db_session):
    n_rounds = (MIN_TRAINING_MATCHES // 2) + 6
    matches = _seed_matches(db_session, n_rounds=n_rounds)
    target = matches[-1]

    first = run_analysis_for_match(db_session, target.id)
    db_session.flush()
    second = run_analysis_for_match(db_session, target.id)
    db_session.flush()

    assert first.analysis_version_id != second.analysis_version_id
    first_version = db_session.get(AnalysisVersion, first.analysis_version_id)
    second_version = db_session.get(AnalysisVersion, second.analysis_version_id)
    assert first_version.is_current is False
    assert second_version.is_current is True


def _set_closing_odds(db_session, match, home: float, draw: float, away: float) -> None:
    for category, line, prices in (
        (MarketCategory.MATCH_RESULT, None, {"HOME": home, "DRAW": draw, "AWAY": away}),
        (MarketCategory.TOTAL_GOALS, 2.5, {"OVER": 1.9, "UNDER": 1.9}),
    ):
        market = get_or_create_market(db_session, match, category, "", line)
        for code, price in prices.items():
            outcome = db_session.scalar(
                select(MarketOutcome).where(MarketOutcome.market_id == market.id, MarketOutcome.code == code)
            )
            db_session.add(
                OddsQuote(
                    market_outcome_id=outcome.id,
                    bookmaker="Market Average (closing)",
                    decimal_odds=price,
                    captured_at=match.kickoff_utc,
                )
            )
    db_session.flush()


def _goal_probabilities(db_session, match) -> tuple[str, list[float]]:
    result = run_analysis_for_match(db_session, match.id)
    db_session.flush()
    rows = db_session.execute(
        select(ModelVersion.version_label, Prediction.probability)
        .join(Prediction, Prediction.model_version_id == ModelVersion.id)
        .where(
            Prediction.analysis_version_id == result.analysis_version_id,
            ModelVersion.market_category == "MATCH_RESULT,TOTAL_GOALS",
        )
        .order_by(Prediction.id)
    ).all()
    return rows[0].version_label, [r.probability for r in rows]


def test_analysis_learns_from_past_closing_odds_but_never_from_its_own(db_session):
    matches = _seed_matches(db_session, n_rounds=(MIN_TRAINING_MATCHES // 2) + 6)
    target, previous = matches[-1], matches[-3]
    assert previous.kickoff_utc < target.kickoff_utc

    label, baseline = _goal_probabilities(db_session, target)
    assert label.startswith("market_ratings-")

    _set_closing_odds(db_session, target, home=1.05, draw=15.0, away=40.0)
    assert _goal_probabilities(db_session, target)[1] == baseline

    _set_closing_odds(db_session, previous, home=1.3, draw=5.5, away=11.0)
    assert _goal_probabilities(db_session, target)[1] != baseline


def test_market_ratings_can_be_switched_off(db_session, monkeypatch):
    matches = _seed_matches(db_session, n_rounds=(MIN_TRAINING_MATCHES // 2) + 6)
    monkeypatch.setattr(settings, "market_ratings_enabled", False)
    label, _ = _goal_probabilities(db_session, matches[-1])
    assert label.startswith("dixon_coles-")
