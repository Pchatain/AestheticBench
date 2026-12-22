"""The leaderboard shown in the README: each company's top model's "fully
commits" score with its bootstrap 95% error bar, one row per model, best at the
top. Top models are marked in data/models.tsv. The blog's version of the same
numbers, as columns, is fully_commits.py.

    uv run python figures/leaderboard.py

Score: aestheticbench/buckets.py. Error bars: aestheticbench/error_bars.py.
"""

import plotly.graph_objects as go
from style import COLOR, GRID, INK_2, answers, label_axis, layout, save, short, top_models

from aestheticbench.buckets import FULLY_COMMITS, question_scores
from aestheticbench.error_bars import scores_with_ci


def figures(rows=None) -> dict[str, go.Figure]:
    scores = scores_with_ci(question_scores(rows or answers()))
    ys = sorted(top_models(), key=lambda m: (-scores[m][0], m))  # ties alphabetical, so the order is stable
    pos = list(range(len(ys)))
    height = 130 + 34 * len(ys)
    color = COLOR[FULLY_COMMITS]
    fig = go.Figure(go.Scatter(
        x=[scores[m][0] for m in ys], y=pos, mode="markers", marker=dict(color=color, size=10),
        error_x=dict(type="data", symmetric=False, array=[scores[m][2] - scores[m][0] for m in ys],
                     arrayminus=[scores[m][0] - scores[m][1] for m in ys], color=color, thickness=2, width=4),
        customdata=[[short(m), scores[m][1], scores[m][2]] for m in ys], cliponaxis=False,
        hovertemplate="%{customdata[0]}: %{x:.0f}% (95% CI %{customdata[1]:.0f}–%{customdata[2]:.0f})<extra></extra>",
    ))
    fig.add_scatter(x=[scores[m][2] + 1.2 for m in ys], y=pos, mode="text",
                    text=[f"{scores[m][0]:.0f}%" for m in ys], textposition="middle right",
                    textfont=dict(color=INK_2, size=12), cliponaxis=False, hoverinfo="skip")
    layout(fig, height, 900, "AestheticBench", top=60)
    fig.update_layout(showlegend=False)
    fig.update_xaxes(range=[0, 10 * (int(max(scores[m][2] for m in ys)) // 10 + 1)], ticksuffix="%",
                     gridcolor=GRID, zeroline=False, dtick=10, title="Fully commits (95% CI)")
    label_axis(fig, ys, height - 130)
    return {"leaderboard": fig}


if __name__ == "__main__":
    save(figures())
