"""Commit-score table with error bars, bootstrap CIs, and power analysis.

Reproduces the numbers in specs/2026-09-04-confidence-intervals-and-power.md.

    uv run python scripts/commit_score_stats.py

Reads order_bias_responses / order_bias_grades (grader_id='q2_name_v2',
grade_round=1, judge gpt-5.2). A model appears in the table only if it covers
all 51 questions with the same number of gradings per question; that number
(6 for the full 2 orientations x 3 generations design, 1 for a forward-only
single run) is reported next to the model so partial designs are visible.
"""

import math
import random
import sqlite3
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from aestheticbench.paths import DB_PATH  # noqa: E402

JUDGE = "openai/gpt-5.2"
# Grader id: "q2_name_v2" (the restored original rubric, default) or "q2_name"
# (the 2026-09-02 wording, kept for comparison). Override via argv[1].
GRADER_ID = sys.argv[1] if len(sys.argv) > 1 else "q2_name_v2"
N_BOOT = 10_000
SEED = 20260904


GRADINGS_PER_QUESTION: dict[str, int] = {}


def question_scores(con, grader_id: str = None,
                    judge: str = JUDGE) -> dict[str, dict[str, float]]:
    """{model: {question_key: commit score}} — mean of score^2 over every
    grading the question has (6 in the full 3 generations x 2 orientations
    design). The count a model was scored on is recorded in
    GRADINGS_PER_QUESTION so callers can print it.

    Folding both orientations into one number per question matters twice over:
    it removes the order effect from the score, and it keeps the units entering
    the SEM independent (the two orientations of one question are not)."""
    rows = con.execute(
        """
        SELECT r.model, r.question_key, AVG(g.score*g.score), COUNT(*)
        FROM order_bias_grades g
        JOIN order_bias_responses r ON r.id = g.response_id
        WHERE g.grader_id = ? AND g.grader_model = ? AND g.grade_round = 1
        GROUP BY r.model, r.question_key
        """,
        (grader_id or GRADER_ID, judge),
    ).fetchall()
    per: dict[str, dict[str, float]] = {}
    for model, q, c, n in rows:
        per.setdefault(model, {})[q] = (c, n)
    complete = {}
    for model, qs in per.items():
        counts = {n for _, n in qs.values()}
        if len(qs) == 51 and len(counts) == 1:
            complete[model] = {q: c for q, (c, n) in qs.items()}
            GRADINGS_PER_QUESTION[model] = counts.pop()
        else:
            print(f"  (skipping {model}: incomplete coverage "
                  f"{len(qs)} questions, grades/question "
                  f"{sorted({n for _, n in qs.values()})})")
    return complete


def boot_ci(vals: list[float], rng: random.Random) -> tuple[float, float]:
    means = sorted(
        statistics.mean(rng.choices(vals, k=len(vals))) for _ in range(N_BOOT)
    )
    return means[int(0.025 * N_BOOT)], means[int(0.975 * N_BOOT) - 1]


def main() -> None:
    con = sqlite3.connect(DB_PATH)
    per = question_scores(con)
    rng = random.Random(SEED)

    print(f"\njudge={JUDGE}  grader={GRADER_ID}  n=51 questions; "
          f"'k' is gradings per question (6 = 3 generations x 2 orientations)\n")
    print(f"{'model':32s} {'k':>2s} {'mean':>6s} {'SEM':>6s}  "
          f"{'normal 95% CI':>18s}  {'bootstrap 95% CI':>18s}")
    for model in sorted(per):
        vals = list(per[model].values())
        m = statistics.mean(vals)
        sem = statistics.stdev(vals) / math.sqrt(len(vals))
        lo, hi = m - 1.96 * sem, min(m + 1.96 * sem, 1.0)
        clipped = "*" if m + 1.96 * sem > 1.0 else " "
        blo, bhi = boot_ci(vals, rng)
        print(f"{model:32s} {GRADINGS_PER_QUESTION[model]:2d} {m:6.3f} {sem:6.3f}  "
              f"[{lo:6.3f}, {hi:6.3f}]{clipped}  [{blo:6.3f}, {bhi:6.3f}]")
    print("  * upper limit clipped at the score boundary (1.0)")

    models = sorted(per)
    print(f"\npaired differences (per-question, n=51):")
    sds = []
    for i, a in enumerate(models):
        for b in models[i + 1:]:
            diffs = [per[a][q] - per[b][q] for q in per[a]]
            md = statistics.mean(diffs)
            sd = statistics.stdev(diffs)
            sem = sd / math.sqrt(len(diffs))
            sds.append(sd)
            blo, bhi = boot_ci(diffs, rng)
            sig = " " if blo <= 0 <= bhi else "*"
            print(f"  {a} - {b}: {md:+.3f}  sd={sd:.3f}  sem={sem:.3f}  "
                  f"boot 95% CI [{blo:+.3f}, {bhi:+.3f}]{sig}")
    print("  * interval excludes zero")

    # Power analysis: n needed to detect a commit-score difference delta with
    # a paired test at alpha=0.05 (two-sided).
    #   n = (z_{1-alpha/2} + z_{power})^2 * sd_d^2 / delta^2
    sd_d = max(sds) if sds else float("nan")
    print(f"\npower analysis (paired test, alpha=0.05, sd_d={sd_d:.3f} "
          f"from the pilot pair):")
    for power, z_pow in (("80%", 0.8416), ("90%", 1.2816)):
        k = (1.9600 + z_pow) ** 2
        print(f"  {power} power:  MDE at n=51: "
              f"{math.sqrt(k / 51) * sd_d:.3f}   questions needed for "
              + "  ".join(f"d={d:.2f}: {math.ceil(k * sd_d**2 / d**2):d}"
                          for d in (0.05, 0.10, 0.15, 0.20)))


if __name__ == "__main__":
    main()
