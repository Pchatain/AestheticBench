"""Bootstrap error bars over questions."""

import random
import statistics

from aestheticbench import error_bars as eb


def test_interval_contains_the_score():
    vals = [0.0] * 30 + [100.0] * 21
    (score, lo, hi), = eb.scores_with_ci({"m": dict(enumerate(vals))}).values()
    assert lo < score < hi


def test_identical_questions_give_no_uncertainty():
    assert eb.bootstrap_ci([50.0] * 51, random.Random(0)) == (50.0, 50.0)


def test_interval_matches_the_normal_approximation_for_a_proportion():
    """With 51 questions scoring 0 or 100 and a mean of 40%, the 95% interval
    is about +/- 1.96 * sqrt(.4 * .6 / 51) = +/- 13.4 points."""
    vals = [100.0] * 20 + [0.0] * 30
    lo, hi = eb.bootstrap_ci(vals, random.Random(1))
    assert abs((hi - lo) / 2 - 1.96 * statistics.pstdev(vals) / len(vals) ** 0.5) < 1.5


def test_the_same_seed_gives_the_same_intervals():
    qs = {"a": {i: float(i % 3 == 0) * 100 for i in range(51)},
          "b": {i: float(i % 2 == 0) * 100 for i in range(51)}}
    assert eb.scores_with_ci(qs) == eb.scores_with_ci(qs)


def test_a_models_interval_does_not_depend_on_which_other_models_are_scored():
    """Plotting a subset of models, or adding new ones, must not move the error
    bars of the models already there."""
    # Varied scores, so two different random draws give visibly different intervals.
    b = {i: (i * 37) % 101 for i in range(51)}
    alone = eb.scores_with_ci({"b": b})["b"]
    with_others = eb.scores_with_ci({"a": {i: float(i) for i in range(51)}, "b": b})["b"]
    assert alone == with_others
