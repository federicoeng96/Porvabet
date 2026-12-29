"""The model for corners, cards, fouls and shots."""

import numpy as np
import pytest

from app.engine.statistical.count_ratings import count_probabilities, fit_count_ratings


@pytest.mark.parametrize(("mean", "spread"), [(1.5, 0.9), (5.5, 1.4), (10.5, 1.0), (24.0, 1.1), (13.0, 1.55)])
def test_the_distribution_has_the_mean_and_spread_asked_for(mean, spread):
    p = count_probabilities(mean, spread)
    k = np.arange(len(p))
    assert p.sum() == pytest.approx(1)
    assert (p * k).sum() == pytest.approx(mean, rel=0.01)
    assert (p * (k - mean) ** 2).sum() / mean == pytest.approx(spread, abs=0.05)


def _season(rng, attack: dict[str, float], rounds: int, level: float = 5.0):
    """Every team against every other, home and away; `defense` is the same for all."""
    pairs = [(h, a) for _ in range(rounds) for h in attack for a in attack if h != a]
    means = np.array([(1.2 * level * attack[h], level * attack[a]) for h, a in pairs])
    return [h for h, _ in pairs], [a for _, a in pairs], rng.poisson(means)


ATTACK = {"Strong": 1.5, "Average": 1.0, "Weak": 0.7, "Other": 0.9}


def test_strengths_and_home_advantage_are_recovered():
    homes, aways, counts = _season(np.random.default_rng(1), ATTACK, rounds=60)
    ratings = fit_count_ratings(homes, aways, counts, np.zeros(len(homes)))
    (home, away, total), (_, strong_away, _) = ratings.expected(["Strong", "Weak"], ["Weak", "Strong"])
    assert home == pytest.approx(1.2 * 5 * 1.5, rel=0.06)
    assert away == pytest.approx(5 * 0.7, rel=0.08)
    assert strong_away == pytest.approx(5 * 1.5, rel=0.06)
    assert total == pytest.approx(home + away)
    # Poisson, plus the margin for new matches. Over 60 seasons drawn like this one the
    # estimates average 1.08 with a standard deviation of 0.06.
    assert ratings.spread == pytest.approx([1.08] * 3, abs=0.2)


def test_damping_brings_the_total_closer_to_the_usual_one_but_not_the_teams():
    homes, aways, counts = _season(np.random.default_rng(1), ATTACK, rounds=30)
    days = np.zeros(len(homes))
    plain = fit_count_ratings(homes, aways, counts, days).expected(["Strong"], ["Average"])[0]
    damped = fit_count_ratings(homes, aways, counts, days, total_damping=0.8).expected(["Strong"], ["Average"])[0]
    assert damped[:2] == pytest.approx(plain[:2])
    assert counts.sum(axis=1).mean() < damped[2] < plain[2]


def test_the_level_of_the_league_follows_the_last_weeks():
    """Twice the cards for everybody in the last month: teams keep their order, the
    level moves most of the way at once."""
    rng = np.random.default_rng(2)
    old, new = _season(rng, ATTACK, rounds=60, level=2), _season(rng, ATTACK, rounds=6, level=4)
    homes, aways = old[0] + new[0], old[1] + new[1]
    counts = np.vstack([old[2], new[2]])
    days = np.concatenate([np.linspace(700, 60, len(old[0])), np.linspace(30, 1, len(new[0]))])
    ratings = fit_count_ratings(homes, aways, counts, days)
    old_total, new_total = old[2].sum(axis=1).mean(), new[2].sum(axis=1).mean()
    total = ratings.expected(homes, aways)[:, 2].mean()
    assert total > (old_total + new_total) / 2
    assert ratings.attack[ratings.teams["Strong"]] > ratings.attack[ratings.teams["Weak"]]


def test_a_team_with_little_history_stays_close_to_the_average():
    homes, aways, counts = _season(np.random.default_rng(3), ATTACK, rounds=30)
    homes, aways, counts = [*homes, "New"], [*aways, "Average"], np.vstack([counts, [30, 5]])
    ratings = fit_count_ratings(homes, aways, counts, np.zeros(len(homes)))
    # Its only match had five times the usual count: less than half of that is believed.
    assert 0 < ratings.attack[ratings.teams["New"]] < np.log(5) / 2
