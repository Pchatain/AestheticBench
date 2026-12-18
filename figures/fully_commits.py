"""Each model's "fully commits" score with its bootstrap 95% error bar.

    uv run python figures/fully_commits.py

Score: aestheticbench/buckets.py. Error bars: aestheticbench/error_bars.py.
"""

import plotly.graph_objects as go
from style import COLOR, GRADED_BY, GRID, INK_2, answers, label_axis, layout, save, short

from aestheticbench.buckets import FULLY_COMMITS, question_scores
from aestheticbench.error_bars import scores_with_ci


def figures(rows=None) -> dict[str, go.Figure]:
    scores = scores_with_ci(question_scores(rows or answers()))
    ys = sorted(scores, key=lambda m: -scores[m][0])
    pos = list(range(len(ys)))
    height = 150 + 30 * len(ys)
    fig = go.Figure(go.Scatter(
        x=[scores[m][0] for m in ys], y=pos, mode="markers", marker=dict(color=COLOR[FULLY_COMMITS], size=10),
        error_x=dict(type="data", symmetric=False, array=[scores[m][2] - scores[m][0] for m in ys],
                     arrayminus=[scores[m][0] - scores[m][1] for m in ys], color=COLOR[FULLY_COMMITS],
                     thickness=2, width=4),
        customdata=[[short(m), scores[m][1], scores[m][2]] for m in ys], cliponaxis=False,
        hovertemplate="%{customdata[0]}: %{x:.0f}% (95% CI %{customdata[1]:.0f}–%{customdata[2]:.0f})<extra></extra>",
    ))
    fig.add_scatter(x=[scores[m][2] + 1.2 for m in ys], y=pos, mode="text",
                    text=[f"{scores[m][0]:.0f}%" for m in ys], textposition="middle right",
                    textfont=dict(color=INK_2, size=12), cliponaxis=False, hoverinfo="skip")
    layout(fig, height, 900, "AestheticBench",
           "Fully commits: picks a side, in its own voice, without appealing to relativism<br>"
           f"Bootstrap 95% CI over 51 questions · {GRADED_BY}", top=110)
    fig.update_layout(showlegend=False)
    fig.update_xaxes(range=[0, 80], ticksuffix="%", gridcolor=GRID, zeroline=False, dtick=10)
    label_axis(fig, ys, height - 180)
    return {"fully_commits": fig}


if __name__ == "__main__":
    save(figures())
