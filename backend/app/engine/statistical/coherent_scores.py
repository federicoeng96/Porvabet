"""Exact-score probabilities that agree with given 1X2 and over/under 2.5 ones.

Every other goals market (double chance, other lines, both teams to score, team
goals) is a sum of exact scores. Reading them all from one matrix whose 1X2 and
over/under 2.5 are exactly the final ones keeps every number on the page coherent:
1X is always 1 plus X, and over 1.5 is never less likely than over 2.5.
"""

import numpy as np

from app.engine.statistical.market_ratings import goals_reproducing, score_matrices

MAX_GOALS = 10
HOME_GOALS, AWAY_GOALS = np.indices((MAX_GOALS + 1, MAX_GOALS + 1))

_RESULT = tuple(np.sign(HOME_GOALS - AWAY_GOALS) == sign for sign in (1, 0, -1))
_OVER = HOME_GOALS + AWAY_GOALS > 2
_PRECISION = 1e-10

# Poisson gives too much to scores with many goals by one team. This takes a little
# off each of them; chosen among 0, 0.01, ... 0.05 on 2017/18-2024/25 only, as the
# lowest log loss of the markets derived here (BACKTEST_SPEC.md).
HIGH_SCORE_PENALTY = 0.03
_EXCESS_GOALS = (HOME_GOALS * (HOME_GOALS - 1) + AWAY_GOALS * (AWAY_GOALS - 1)) / 2


def coherent_score_matrices(targets: np.ndarray, high_score_penalty: float = HIGH_SCORE_PENALTY) -> np.ndarray:
    """One 11 x 11 matrix (home goals x away goals) for each row of
    [home, draw, away, over 2.5] probabilities.

    Starts from the Poisson scores closest to the targets, then rescales the
    home/draw/away cells and the over/under cells in turn until both match: the
    smallest change that makes them exact (iterative proportional fitting)."""
    targets = np.asarray(targets, dtype=float)
    matrices = score_matrices(*goals_reproducing(targets)[0].T) * np.exp(-high_score_penalty * _EXCESS_GOALS)
    for _ in range(500):
        for column, cells in enumerate(_RESULT):
            matrices[:, cells] *= (targets[:, column] / matrices[:, cells].sum(axis=1))[:, None]
        over = matrices[:, _OVER].sum(axis=1)
        if np.abs(over - targets[:, 3]).max(initial=0.0) < _PRECISION:
            break
        matrices[:, _OVER] *= (targets[:, 3] / over)[:, None]
        matrices[:, ~_OVER] *= ((1 - targets[:, 3]) / (1 - over))[:, None]
    return matrices
