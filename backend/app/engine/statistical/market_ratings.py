"""Team strengths learned from past matches' closing odds, on top of goals.

Adapted from Popepo-Bet (models/market.py, models/ratings.py), MIT License,
Copyright (c) 2026 Renindstone — full notice in THIRD_PARTY_NOTICES.md.

One match's score says little about how strong a team is; its closing odds sum
up almost everything that was known before kickoff. So each past match enters
the fit twice: with its real goals, and with the expected goals implied by its
closing odds (margin removed), the latter with its own weight and a much
shorter half-life.

No leakage: the odds used are those of matches already played. The odds of the
match being predicted are never an input — see `GoalMatchInput.market_goals`.
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta

import numpy as np
from scipy.optimize import brentq, minimize, minimize_scalar
from scipy.stats import poisson

from app.config import settings
from app.engine.statistical.dixon_coles import DixonColesModel, DixonColesParams, GoalMatchInput

# football-data.co.uk (data.php): since this date Pinnacle's feed is
# "systematically out of date relative to odds for other bookmakers, including
# both the pre-closing and closing odds". Stale prices are not closing prices:
# neither the backtest nor the ratings may use them from here on.
PINNACLE_UNRELIABLE_SINCE = date(2025, 7, 23)
CLOSING_BOOKMAKERS = ("Pinnacle (closing)", "Market Average (closing)", "Bet365 (closing)")
# Until 2018/19 the source has no closing over/under at all, only this one.
OVER_UNDER_BOOKMAKERS = (*CLOSING_BOOKMAKERS, "Market Average")

IMPLIED_RHO = -0.05  # low-score correction assumed when inverting the odds
MAX_IMPLIED_RMSE = 0.02  # odds no scoreline matrix can reproduce are data errors
MIN_WEIGHT = 1e-4  # observations below this no longer move the fit
_GOALS = np.arange(11)
_HOME, _AWAY = np.indices((len(_GOALS), len(_GOALS)))


def implied_goals_from_quotes(
    quotes: Sequence[tuple[date, dict[str, dict[str, float]], dict[str, dict[str, float]]]],
) -> list[tuple[float, float] | None]:
    """`implied_goals` from each match's date and `{bookmaker: {outcome: odds}}`
    for 1X2 (H/D/A) and over/under 2.5 (OVER/UNDER)."""

    def pick(by_bookmaker, names, outcomes, match_date):
        for name in names:
            if name.startswith("Pinnacle") and match_date >= PINNACLE_UNRELIABLE_SINCE:
                continue
            prices = [by_bookmaker.get(name, {}).get(outcome) for outcome in outcomes]
            if all(price is not None and price > 1.0 for price in prices):
                return prices
        return None

    odds = []
    for match_date, result, over_under in quotes:
        three_way = pick(result, CLOSING_BOOKMAKERS, ("H", "D", "A"), match_date)
        two_way = pick(over_under, OVER_UNDER_BOOKMAKERS, ("OVER", "UNDER"), match_date)
        odds.append((three_way, two_way) if three_way and two_way else None)
    return implied_goals(odds)


def remove_margin(odds: Sequence[float], total: float = 1.0) -> np.ndarray:
    """Fair probabilities from decimal odds. Power method: unlike dividing by the
    total, it takes more margin off longshots, where bookmakers put more of it. `total` is
    what the probabilities add up to: 2 for double chance, where two outcomes in three win."""
    implied = 1.0 / np.asarray(odds, dtype=float)
    try:
        power = brentq(lambda k: float((implied**k).sum()) - total, 0.5, 3.0)
    except ValueError:  # not a coherent set of prices for one market
        return implied * total / implied.sum()
    return implied**power


def score_matrices(lam: np.ndarray, mu: np.ndarray) -> np.ndarray:
    """Probability of each home-away score, for each pair of expected goals (N x 11 x 11)."""
    m = poisson.pmf(_GOALS, lam[:, None])[:, :, None] * poisson.pmf(_GOALS, mu[:, None])[:, None, :]
    m[:, 0, 0] *= 1 - lam * mu * IMPLIED_RHO
    m[:, 0, 1] *= 1 + lam * IMPLIED_RHO
    m[:, 1, 0] *= 1 + mu * IMPLIED_RHO
    m[:, 1, 1] *= 1 - IMPLIED_RHO
    return m / m.sum(axis=(1, 2), keepdims=True)


def _market_probabilities(lam: np.ndarray, mu: np.ndarray) -> np.ndarray:
    """[home, draw, away, over 2.5] for each pair of expected goals (N x 4)."""
    m = score_matrices(lam, mu)
    return np.stack(
        [m[:, _HOME > _AWAY].sum(1), m[:, _HOME == _AWAY].sum(1), m[:, _HOME < _AWAY].sum(1),
         m[:, _HOME + _AWAY > 2].sum(1)],
        axis=1,
    )  # fmt: skip


def implied_goals(
    odds: Sequence[tuple[Sequence[float], Sequence[float]] | None],
) -> list[tuple[float, float] | None]:
    """Expected goals (home, away) whose scoreline matrix best reproduces each
    match's `((home, draw, away), (over, under))` odds. None where odds are
    missing or cannot be reproduced."""
    present = [i for i, o in enumerate(odds) if o is not None]
    out: list[tuple[float, float] | None] = [None] * len(odds)
    if not present:
        return out
    target = np.array(
        [[*remove_margin(odds[i][0]), remove_margin(odds[i][1])[0]] for i in present]
    )
    goals, rmse = goals_reproducing(target)
    for i, (home, away), error in zip(present, goals, rmse, strict=True):
        if error <= MAX_IMPLIED_RMSE:
            out[i] = (float(home), float(away))
    return out


def goals_reproducing(target: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Expected goals (N x 2) closest to each row of [home, draw, away, over 2.5]
    probabilities, and how far off they are. Gauss-Newton, all matches at once."""
    x = np.tile(np.log([1.45, 1.15]), (len(target), 1))
    eps = 1e-5
    active = np.arange(len(x))  # each match stops on its own: no match affects another
    for _ in range(40):
        point = x[active]
        base = _market_probabilities(*np.exp(point).T)
        jac = np.empty((len(point), 4, 2))
        for k in range(2):
            shifted = point.copy()
            shifted[:, k] += eps
            jac[:, :, k] = (_market_probabilities(*np.exp(shifted).T) - base) / eps
        normal = np.einsum("nik,nil->nkl", jac, jac) + 1e-9 * np.eye(2)
        gradient = np.einsum("nik,ni->nk", jac, base - target[active])
        step = np.clip(np.linalg.solve(normal, gradient[:, :, None])[:, :, 0], -0.5, 0.5)
        x[active] = np.clip(point - step, np.log(0.05), np.log(6.0))
        active = active[np.abs(step).max(axis=1) >= 1e-8]
        if not len(active):
            break
    goals = np.exp(x)
    return goals, np.sqrt(((_market_probabilities(*goals.T) - target) ** 2).mean(axis=1))


class MarketRatingsModel(DixonColesModel):
    """Same predictions interface as `DixonColesModel`, different fit."""

    def __init__(
        self,
        market_weight: float = 4096,
        market_half_life_days: float = 15,
        goals_half_life_days: float = 385,
        shrinkage: float = 2,
    ) -> None:
        """`market_weight`: how many real matches one match's closing odds count
        for, when both are recent. `shrinkage`: L2 pull of every team towards the
        league average, which is what teams with little history mostly get.

        Defaults chosen on seasons 2017/18-2024/25 only, by
        `scripts/compare_goal_models.py tune` (see BACKTEST_SPEC.md)."""
        super().__init__(xi=float(np.log(2) / goals_half_life_days))
        self.market_weight = market_weight
        self.market_half_life_days = market_half_life_days
        self.shrinkage = shrinkage

    def oldest_useful_odds(self, as_of: date) -> date:
        """Odds of matches played before this day weigh less than `MIN_WEIGHT`."""
        half_lives = np.log2(self.market_weight / MIN_WEIGHT)
        return as_of - timedelta(days=int(np.ceil(half_lives * self.market_half_life_days)))

    def fit(self, matches: list[GoalMatchInput], as_of: date | None = None) -> DixonColesParams:
        if not matches:
            raise ValueError("Cannot fit the market ratings model on an empty match list")
        as_of = as_of or max(m.match_date for m in matches)
        teams = sorted({m.home_team for m in matches} | {m.away_team for m in matches})
        n = len(teams)
        index = {t: i for i, t in enumerate(teams)}
        home = np.array([index[m.home_team] for m in matches])
        away = np.array([index[m.away_team] for m in matches])
        age = np.array([(as_of - m.match_date).days for m in matches], dtype=float)
        goals = np.array([(m.home_goals, m.away_goals) for m in matches], dtype=float)
        goals_weight = np.exp(-self.xi * age)
        market = np.array([m.market_goals or (0.0, 0.0) for m in matches], dtype=float)
        market_weight = np.where(
            [m.market_goals is not None for m in matches],
            self.market_weight * 0.5 ** (age / self.market_half_life_days),
            0.0,
        )
        # Poisson likelihood is linear in the observed goals, so a match's two
        # observations collapse into one: summed weights, summed weighted goals.
        weight = goals_weight + np.where(market_weight >= MIN_WEIGHT, market_weight, 0.0)
        total = goals_weight[:, None] * goals + (weight - goals_weight)[:, None] * market

        def objective(x: np.ndarray) -> tuple[float, np.ndarray]:
            level, home_adv, attack, defense = x[0], x[1], x[2 : 2 + n], x[2 + n :]
            eta_home = level + home_adv + attack[home] + defense[away]
            eta_away = level + attack[away] + defense[home]
            lam, mu = np.exp(eta_home), np.exp(eta_away)
            value = (weight * (lam + mu)).sum() - total[:, 0] @ eta_home - total[:, 1] @ eta_away
            value += 0.5 * self.shrinkage * (attack @ attack + defense @ defense)
            d_home, d_away = weight * lam - total[:, 0], weight * mu - total[:, 1]
            gradient = np.concatenate(
                [
                    [d_home.sum() + d_away.sum(), d_home.sum()],
                    np.bincount(home, d_home, n) + np.bincount(away, d_away, n) + self.shrinkage * attack,
                    np.bincount(away, d_home, n) + np.bincount(home, d_away, n) + self.shrinkage * defense,
                ]
            )
            return float(value), gradient

        start = np.zeros(2 + 2 * n)
        start[0], start[1] = np.log(max(total.sum() / (2 * weight.sum()), 0.1)), 0.2
        fitted = minimize(objective, start, jac=True, method="L-BFGS-B", options={"maxiter": 2000}).x
        level, home_adv, attack, defense = fitted[0], fitted[1], fitted[2 : 2 + n], fitted[2 + n :]
        lam = np.exp(level + home_adv + attack[home] + defense[away])
        mu = np.exp(level + attack[away] + defense[home])

        self.params = DixonColesParams(
            teams=teams,
            attack=dict(zip(teams, attack.tolist(), strict=True)),
            # DixonColesParams has no separate goal level: it rides on `defense`.
            defense=dict(zip(teams, (defense + level).tolist(), strict=True)),
            home_advantage=float(home_adv),
            rho=_fit_rho(goals, lam, mu, goals_weight),
            fitted_at=datetime.now(UTC),
            training_cutoff=as_of,
            n_matches=len(matches),
        )
        return self.params


def _fit_rho(goals: np.ndarray, lam: np.ndarray, mu: np.ndarray, weight: np.ndarray) -> float:
    """Low-score correction, from real scores only (odds don't show scorelines)."""
    h, a = goals.T
    cells = [
        ((h == 0) & (a == 0), -lam * mu),
        ((h == 0) & (a == 1), lam),
        ((h == 1) & (a == 0), mu),
        ((h == 1) & (a == 1), -np.ones_like(lam)),
    ]

    def negative_log_likelihood(rho: float) -> float:
        return -sum(
            float((weight[cell] * np.log(np.maximum(1 + rho * slope[cell], 1e-10))).sum())
            for cell, slope in cells
        )

    return float(minimize_scalar(negative_log_likelihood, bounds=(-0.25, 0.15), method="bounded").x)


def active_goals_model() -> DixonColesModel:
    """The goals model in use, live and in the backtests (see `Settings`)."""
    return MarketRatingsModel() if settings.market_ratings_enabled else DixonColesModel()
