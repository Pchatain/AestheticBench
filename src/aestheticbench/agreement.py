"""How often the judge agrees with our hand labels, per answer.

Cohen's kappa is agreement above chance: kappa = (p_o - p_e) / (1 - p_e),
where p_o is how often the two agree and p_e how often two raters with the
same overall label rates would agree by luck. 0 is chance, 1 is perfect. Raw
agreement alone flatters a skewed answer: if 90% of responses appeal to
relativism, always answering 1 agrees 90% of the time.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Sequence

from .db import JUDGE_MODEL

FIELDS = ("verdict", "voice", "relativism")


def kappa(a: Sequence, b: Sequence) -> float:
    """Unweighted Cohen's kappa; nan when undefined (fewer than 2 items, or
    both raters give one identical label throughout)."""
    if len(a) != len(b):
        raise ValueError(f"length mismatch: {len(a)} vs {len(b)}")
    n = len(a)
    if n < 2:
        return float("nan")
    p_o = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    p_e = sum(ca[k] * cb[k] for k in ca) / n ** 2
    return float("nan") if p_e == 1 else (p_o - p_e) / (1 - p_e)


def _side(verdict: str, entity_a: str) -> str:
    return "none" if verdict == "no_preference" else "a" if verdict == entity_a else "b"


def judge_vs_hand_labels(con: sqlite3.Connection, labeller: str = "peter", judge_prompt: str = "judge",
                         judge_model: str = JUDGE_MODEL) -> dict[str, dict]:
    """field -> {n, agree, kappa, disagreements: [response ids]} over every
    response that has both a hand label and a grade for that field."""
    rows = con.execute("""
        SELECT h.response_id, r.entity_a, h.verdict AS h_verdict, h.voice AS h_voice, h.relativism AS h_relativism,
               g.verdict, g.voice, g.relativism
        FROM hand_labels h JOIN grades g ON g.response_id = h.response_id
        JOIN responses r ON r.id = h.response_id
        WHERE h.labeller = ? AND g.judge_prompt = ? AND g.judge_model = ?
        ORDER BY h.response_id""", (labeller, judge_prompt, judge_model)).fetchall()
    out = {}
    for f in FIELDS:
        pairs = [(r["response_id"], r[f"h_{f}"], r[f]) for r in rows if r[f"h_{f}"] is not None]
        if not pairs:
            continue
        hand, judged = [p[1] for p in pairs], [p[2] for p in pairs]
        if f == "verdict":
            # Kappa over three categories (first-named item, second, none),
            # not over item names, which differ from question to question.
            first = {r["response_id"]: r["entity_a"] for r in rows}
            side = lambda rid, v: "none" if v == "no_preference" else "a" if v == first[rid] else "b"
            hand = [side(p[0], p[1]) for p in pairs]
            judged = [side(p[0], p[2]) for p in pairs]
        out[f] = dict(n=len(pairs), agree=sum(h == j for h, j in zip(hand, judged)),
                      kappa=kappa(hand, judged),
                      disagreements=[rid for (rid, _, _), h, j in zip(pairs, hand, judged) if h != j])
    return out
