"""Error bars: a percentile bootstrap over the questions.

A model's score is the mean of its 51 question scores (buckets.question_scores).
To see how much that mean depends on which questions happened to be in the
benchmark, draw 51 questions with replacement, take the mean, and repeat
10,000 times. The middle 95% of those means is the error bar.

Questions are resampled, not individual answers, because the two answers to
one question (one per order) are not independent of each other.

These are 95% intervals for each model on its own, not corrected for
comparing 30 models at once.
"""

from __future__ import annotations

import random
import statistics

N_BOOT = 10_000
SEED = 20260904


def bootstrap_ci(values: list[float], rng: random.Random, n_boot: int = N_BOOT) -> tuple[float, float]:
    means = sorted(statistics.mean(rng.choices(values, k=len(values))) for _ in range(n_boot))
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1]


def scores_with_ci(question_scores: dict[str, dict[str, float]],
                   seed: int = SEED) -> dict[str, tuple[float, float, float]]:
    """model -> (score, lower, upper). Each model draws from its own random
    stream, seeded by the seed and its name, so its interval is reproducible
    and doesn't move when other models are added or left out."""
    out = {}
    for model in sorted(question_scores):
        vals = list(question_scores[model].values())
        lo, hi = bootstrap_ci(vals, random.Random(f"{seed}:{model}"))
        out[model] = (statistics.mean(vals), lo, hi)
    return out
