"""Corners, cards, fouls and shots: how many each team and both together will have.

Every team has a strength in making the event happen and one in conceding it, on top
of the league's level and of the home advantage. Recent matches count more, and teams
with little history stay close to the league average.

Three things a plain Poisson gets wrong on these counts are corrected with the data:

- the spread. Corners and shots of one team swing more than a Poisson says, cards
  less; for both teams together the two effects mostly cancel out, because a team
  that attacks more leaves less of the ball to the other. So one team and the total
  each have their own spread (variance / mean).
- the level. How many cards or shots a league has drifts from season to season, faster
  than the teams' strengths: it has its own, shorter memory.
- the total. For corners and shots, matches with many expected and matches with few are
  less different than the sum of the two teams says: `total_damping` brings the total
  closer to the league's usual one.

The parameters were chosen on 2017/18-2024/25 only, one set for every count except
`total_damping` (BACKTEST_SPEC.md).
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.special import gammaln

SIDES = ("HOME", "AWAY", None)  # None: both teams together
# New matches are off by a bit more than the ones used for the fit.
NEW_MATCH_SPREAD = 1.08


@dataclass(frozen=True)
class CountRatings:
    teams: dict[str, int]
    attack: np.ndarray
    defense: np.ndarray
    level: float
    home_advantage: float
    spread: np.ndarray  # variance / mean, in the order of SIDES
    total_damping: float
    n_matches: int

    def expected(self, home_teams: Sequence[str], away_teams: Sequence[str]) -> np.ndarray:
        """Mean count of each match (rows) for each of SIDES (columns)."""
        h, a = (np.array([self.teams[t] for t in names]) for names in (home_teams, away_teams))
        home = np.exp(self.level + self.home_advantage + self.attack[h] + self.defense[a])
        away = np.exp(self.level + self.attack[a] + self.defense[h])
        return _with_total(home, away, self.level, self.home_advantage, self.total_damping)

    def probabilities(self, home_teams: Sequence[str], away_teams: Sequence[str]) -> np.ndarray:
        """P(0), P(1), ... (last axis) for each match and each of SIDES."""
        return count_probabilities(self.expected(home_teams, away_teams), self.spread)


def _with_total(home: np.ndarray, away: np.ndarray, level: float, home_advantage: float, damping: float) -> np.ndarray:
    usual = np.exp(level) * (1 + np.exp(home_advantage))
    return np.stack([home, away, usual * ((home + away) / usual) ** damping], axis=1)


def fit_count_ratings(
    home_teams: Sequence[str],
    away_teams: Sequence[str],
    counts: np.ndarray,  # N x 2, home and away
    days_ago: np.ndarray,
    half_life_days: float = 240,
    level_half_life_days: float = 45,
    dominance_shrinkage: float = 25,
    pace_shrinkage: float = 70,
    total_damping: float = 1,
) -> CountRatings:
    teams = {t: i for i, t in enumerate(sorted({*home_teams, *away_teams}))}
    n = len(teams)
    h = np.array([teams[t] for t in home_teams])
    a = np.array([teams[t] for t in away_teams])
    y = np.concatenate([counts[:, 0], counts[:, 1]]).astype(float)
    attacker, defender = np.concatenate([h, a]), np.concatenate([a, h])
    at_home = np.repeat([1.0, 0.0], len(h))
    days_ago = np.asarray(days_ago, dtype=float)
    weight = np.tile(0.5 ** (days_ago / half_life_days), 2)

    # A team's attack + defense is how much it adds to the total of its matches, attack -
    # defense how much of it goes its way: they vary by different amounts across teams.
    same = np.eye(n) * (pace_shrinkage + dominance_shrinkage) / 2
    opposite = np.eye(n) * (pace_shrinkage - dominance_shrinkage) / 2
    penalty = np.zeros((2 + 2 * n, 2 + 2 * n))
    penalty[2:, 2:] = np.block([[same, opposite], [opposite, same]])

    # Penalised Poisson likelihood, Newton's method. x = [level, home, attack, defense]
    x = np.zeros(2 + 2 * n)
    x[0] = np.log(max((weight * y).sum() / weight.sum(), 0.05))

    def fitted() -> np.ndarray:
        return np.exp(x[0] + x[1] * at_home + x[2 + attacker] + x[2 + n + defender])

    for _ in range(25):
        mean = fitted()
        w, r = weight * mean, weight * (y - mean)
        gradient = np.concatenate(
            [[r.sum(), r @ at_home], np.bincount(attacker, r, n), np.bincount(defender, r, n)]
        ) - penalty @ x
        diagonal = np.diag(
            np.concatenate([[w.sum(), w @ at_home], np.bincount(attacker, w, n), np.bincount(defender, w, n)])
        )
        cross = np.zeros((2 + 2 * n, 2 + 2 * n))
        cross[0, 1] = w @ at_home
        for row, weights in ((0, w), (1, w * at_home)):
            cross[row, 2 : 2 + n] = np.bincount(attacker, weights, n)
            cross[row, 2 + n :] = np.bincount(defender, weights, n)
        cross[2 : 2 + n, 2 + n :] = np.bincount(attacker * n + defender, w, n * n).reshape(n, n)
        step = np.linalg.solve(diagonal + cross + cross.T + penalty, gradient)
        x += np.clip(step, -1, 1)
        if np.abs(step).max() < 1e-7:
            break

    mean = fitted()
    recent = np.tile(0.5 ** (days_ago / level_half_life_days), 2)
    drift = np.log(max((recent * y).sum(), 0.05) / (recent * mean).sum())
    expected = _with_total(*mean.reshape(2, -1), x[0], x[1], total_damping)
    observed = np.column_stack([counts, counts.sum(axis=1)])
    match_weight = weight[: len(h)]
    spread = match_weight @ ((observed - expected) ** 2 / expected) / match_weight.sum()
    return CountRatings(
        teams=teams,
        attack=x[2 : 2 + n],
        defense=x[2 + n :],
        level=float(x[0] + drift),
        home_advantage=float(x[1]),
        spread=NEW_MATCH_SPREAD * spread,
        total_damping=total_damping,
        n_matches=len(h),
    )


def count_probabilities(mean: np.ndarray, spread: np.ndarray, size: int = 80) -> np.ndarray:
    """P(0), P(1), ... for each mean and variance/mean ratio (last axis): negative
    binomial when wider than a Poisson, Conway-Maxwell-Poisson when narrower."""
    mean, spread = np.broadcast_arrays(np.asarray(mean, dtype=float), np.asarray(spread, dtype=float))
    mean, spread = mean[..., None], spread[..., None]
    k = np.arange(size)
    wide = spread > 1.001
    r = mean / np.where(wide, spread - 1, 1)
    negative_binomial = gammaln(k + r) - gammaln(r) + k * np.log1p(-1 / np.where(wide, spread, 2))
    # A Poisson raised to 1/spread; the shift keeps its mean where asked.
    centre = np.maximum(mean + (1 - spread) / 2, 0.05)
    narrow = (k * np.log(centre) - gammaln(k + 1)) / np.maximum(spread, 0.2)
    log_p = np.where(wide, negative_binomial - gammaln(k + 1), narrow)
    p = np.exp(log_p - log_p.max(axis=-1, keepdims=True))
    return p / p.sum(axis=-1, keepdims=True)
