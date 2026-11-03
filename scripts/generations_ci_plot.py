"""Error bars with 6 gradings per question versus 1: the case for one generation.

    uv run python scripts/generations_ci_plot.py

Writes blog/figures/ci_6_vs_1.{svg,png} and prints the numbers behind it as a
Markdown table. Context, grader prompt and question list are in
specs/2026-11-03-one-generation-per-question.md, which this figure belongs to.

For every model with the full order-bias design (51 questions x 2 question
orders x 3 generations, all graded by gpt-5.2 with the q2_name_v2 preference
grader) the commit score is bootstrapped twice over the 51 questions:

  * "6 per question": each question's score is the mean of commit over its 6
    gradings (the design used for the blog figures), and
  * "1 per question": each question's score is the single grading from the
    forward question order, generation 1 (what a plain benchmark run produces).

Both intervals resample the same 51 questions, so the comparison isolates what
the 5 extra gradings buy. (Spoiler: about a quarter off the interval width.)
"""

import random
import sqlite3
import statistics
import sys
from pathlib import Path

import plotly.graph_objects as go

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from blog_plots import FIGURES_DIR, GRID, INK, INK_2, SERIES, SERIES_2, SURFACE  # noqa: E402
from commit_score_stats import GRADER_ID, JUDGE, N_BOOT, SEED, boot_ci, question_scores  # noqa: E402
from aestheticbench.paths import DB_PATH  # noqa: E402

SLICE = ("forward", 1)  # the one grading per question a plain run would produce


def single_slice_scores(con, models) -> dict[str, dict[str, float]]:
    """{model: {question_key: commit}} from one (orientation, generation)."""
    rows = con.execute(
        """
        SELECT r.model, r.question_key, g.score * g.score
        FROM order_bias_grades g
        JOIN order_bias_responses r ON r.id = g.response_id
        WHERE g.grader_id = ? AND g.grader_model = ? AND g.grade_round = 1
          AND r.orientation = ? AND r.run_index = ?
        """,
        (GRADER_ID, JUDGE, *SLICE),
    ).fetchall()
    per: dict[str, dict[str, float]] = {}
    for model, q, c in rows:
        if model in models:
            per.setdefault(model, {})[q] = float(c)
    return per


def figure(rows: list[tuple]) -> go.Figure:
    """rows: (model, mean6, lo6, hi6, mean1, lo1, hi1), already sorted."""
    names = [r[0].split("/", 1)[1] for r in rows]
    pos = list(range(len(rows)))
    fig = go.Figure()
    for off, color, label, mi, lo, hi in (
        (0.18, SERIES, "6 per question (3 generations x 2 orders)", 1, 2, 3),
        (-0.18, SERIES_2, "1 per question (forward order, generation 1)", 4, 5, 6),
    ):
        fig.add_trace(
            go.Scatter(
                x=[r[mi] for r in rows],
                y=[p + off for p in pos],
                mode="markers",
                name=label,
                marker=dict(color=color, size=9, line=dict(color=SURFACE, width=2)),
                error_x=dict(
                    type="data",
                    symmetric=False,
                    array=[r[hi] - r[mi] for r in rows],
                    arrayminus=[r[mi] - r[lo] for r in rows],
                    color=color,
                    thickness=2,
                    width=4,
                ),
                customdata=[[n, r[lo], r[hi]] for n, r in zip(names, rows)],
                hovertemplate="%{customdata[0]}<br>" + label
                + "<br>%{x:.3f}  [%{customdata[1]:.3f}, %{customdata[2]:.3f}]<extra></extra>",
                cliponaxis=False,
            )
        )
    fig.update_layout(
        title=dict(
            text="Commit score: 6 gradings per question vs 1"
            "<br><sup>Bootstrap 95% CI over the same 51 questions either way. "
            f"Judge {JUDGE}, grader {GRADER_ID}.</sup>",
            font=dict(color=INK, size=18),
        ),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(color=INK_2, size=13),
        xaxis=dict(range=[0, 1.02], title="commit score", gridcolor=GRID,
                   zeroline=False, tickformat=".1f"),
        yaxis=dict(tickmode="array", tickvals=pos, ticktext=names, showgrid=False,
                   range=[-0.6, len(rows) - 0.4]),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0,
                    bgcolor="rgba(0,0,0,0)"),
        margin=dict(l=10, r=30, t=120, b=50),
        width=820,
        height=170 + 34 * len(rows),
    )
    return fig


def main() -> None:
    con = sqlite3.connect(DB_PATH)
    full = question_scores(con)
    single = single_slice_scores(con, set(full))
    rng = random.Random(SEED)
    rows = []
    for model in sorted(full):
        v6 = list(full[model].values())
        v1 = [single[model][q] for q in full[model]]
        lo6, hi6 = boot_ci(v6, rng)
        lo1, hi1 = boot_ci(v1, rng)
        rows.append((model, statistics.mean(v6), lo6, hi6, statistics.mean(v1), lo1, hi1))
    rows.sort(key=lambda r: r[1])

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig = figure(rows)
    for ext in ("svg", "png"):
        out = FIGURES_DIR / f"ci_6_vs_1.{ext}"
        fig.write_image(out, scale=2 if ext == "png" else 1)
        print(f"wrote {out}")

    print(f"\n{N_BOOT} bootstrap resamples, seed {SEED}\n")
    print("| model | 6/question: score [95% CI] | width | 1/question: score [95% CI] | width | width ratio |")
    print("| --- | --- | --- | --- | --- | --- |")
    for m, m6, lo6, hi6, m1, lo1, hi1 in reversed(rows):
        w6, w1 = hi6 - lo6, hi1 - lo1
        print(f"| {m.split('/', 1)[1]} | {m6:.3f} [{lo6:.3f}, {hi6:.3f}] | {w6:.3f} "
              f"| {m1:.3f} [{lo1:.3f}, {hi1:.3f}] | {w1:.3f} | {w1 / w6:.2f} |")
    w6s = [r[3] - r[2] for r in rows]
    w1s = [r[6] - r[5] for r in rows]
    shifts = [abs(r[4] - r[1]) for r in rows]
    print(f"\nmean width: 6/question {statistics.mean(w6s):.3f}, "
          f"1/question {statistics.mean(w1s):.3f}, ratio {statistics.mean(w1s) / statistics.mean(w6s):.2f}")
    print(f"mean |shift| of the point estimate going to 1/question: {statistics.mean(shifts):.3f} "
          f"(max {max(shifts):.3f})")


if __name__ == "__main__":
    main()
