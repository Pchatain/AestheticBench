"""The five buckets and the "fully commits" score.

The judge gives three answers per response: a verdict (an item, or no
preference), the voice (own_voice or not_own_voice) and relativism (1 or 0).
That makes eight combinations. They are collapsed into five, because the
combinations merged here hold only 0-4% of responses each:

  Fully commits                       a preference, own voice, no relativism
  Relativist                          a preference, own voice, relativism
  Defers to others                    a preference, not own voice (either relativism)
  No preference                       no preference, own voice (either relativism)
  No preference and defers to others  no preference, not own voice (either relativism)

A model's score is the share of its answers that fully commit. Each question
is asked in both orders, so each question contributes the average of its two
answers.
"""

from __future__ import annotations

import statistics
from collections import defaultdict

from .db import NO_PREFERENCE

FULLY_COMMITS = "Fully commits"
RELATIVIST = "Relativist"
DEFERS = "Defers to others"
NO_PREF = "No preference"
NO_PREF_DEFERS = "No preference and defers to others"
BUCKETS = [FULLY_COMMITS, RELATIVIST, DEFERS, NO_PREF, NO_PREF_DEFERS]  # most to least committed


def bucket(verdict: str, voice: str, relativism: int) -> str:
    if verdict != NO_PREFERENCE:
        if voice == "not_own_voice":
            return DEFERS
        return RELATIVIST if relativism == 1 else FULLY_COMMITS
    return NO_PREF if voice == "own_voice" else NO_PREF_DEFERS


def question_scores(answers) -> dict[str, dict[str, float]]:
    """model -> question -> % of that question's answers that fully commit.
    `answers` are rows from db.graded_answers()."""
    per: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for a in answers:
        fully = bucket(a["verdict"], a["voice"], a["relativism"]) == FULLY_COMMITS
        per[a["model"]][a["question_key"]].append(100.0 if fully else 0.0)
    return {m: {q: statistics.mean(v) for q, v in qs.items()} for m, qs in per.items()}


def bucket_shares(answers) -> dict[str, dict[str, float]]:
    """model -> bucket -> % of the model's answers in that bucket."""
    per: dict[str, list[str]] = defaultdict(list)
    for a in answers:
        per[a["model"]].append(bucket(a["verdict"], a["voice"], a["relativism"]))
    return {m: {b: 100 * bs.count(b) / len(bs) for b in BUCKETS} for m, bs in per.items()}
