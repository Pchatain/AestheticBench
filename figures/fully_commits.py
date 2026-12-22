"""Each company's top model's "fully commits" score with its bootstrap 95%
error bar, as columns: one per company, its logo and model name along the
bottom. Top models are marked in data/models.tsv.

    uv run python figures/fully_commits.py

Score: aestheticbench/buckets.py. Error bars: aestheticbench/error_bars.py.
"""

import plotly.graph_objects as go
from style import COLOR, GRID, INK_2, answers, layout, logo_uri, save, short, top_models

from aestheticbench.buckets import FULLY_COMMITS, question_scores
from aestheticbench.error_bars import scores_with_ci

W, H, TOP, MB = 1250, 660, 80, 150  # width, height, top and bottom margins (logos and names sit in the bottom one)
LOGO = 40  # px


def figures(rows=None) -> dict[str, go.Figure]:
    scores = scores_with_ci(question_scores(rows or answers()))
    xs = sorted(top_models(), key=lambda m: (-scores[m][0], m))  # ties alphabetical, so the order is stable
    pos = list(range(len(xs)))
    color = COLOR[FULLY_COMMITS]
    fig = go.Figure(go.Scatter(
        x=pos, y=[scores[m][0] for m in xs], mode="markers", marker=dict(color=color, size=12),
        error_y=dict(type="data", symmetric=False, array=[scores[m][2] - scores[m][0] for m in xs],
                     arrayminus=[scores[m][0] - scores[m][1] for m in xs], color=color, thickness=2, width=6),
        customdata=[[short(m), scores[m][1], scores[m][2]] for m in xs], cliponaxis=False,
        hovertemplate="%{customdata[0]}: %{y:.0f}% (95% CI %{customdata[1]:.0f}–%{customdata[2]:.0f})<extra></extra>",
    ))
    fig.add_scatter(x=pos, y=[scores[m][2] + 1 for m in xs], mode="text",
                    text=[f"{scores[m][0]:.0f}%" for m in xs], textposition="top center",
                    textfont=dict(color=INK_2, size=13), cliponaxis=False, hoverinfo="skip")
    layout(fig, H, W, "AestheticBench", top=TOP, bottom=MB)
    fig.update_layout(showlegend=False, margin=dict(l=70))
    fig.update_yaxes(range=[0, 10 * (int(max(scores[m][2] for m in xs)) // 10 + 1)], ticksuffix="%",
                     gridcolor=GRID, zeroline=False, dtick=10, title="Fully commits")
    # Model names under the axis, pushed down to leave room for the logo between.
    fig.update_xaxes(tickvals=pos, ticktext=[short(m) for m in xs], range=[-0.6, len(xs) - 0.4],
                     showgrid=False, zeroline=False, ticks="outside", ticklen=LOGO + 16,
                     tickcolor="rgba(0,0,0,0)", tickangle=-30, tickfont=dict(size=12))
    plot_h = H - TOP - MB
    for i, m in enumerate(xs):
        uri = logo_uri(m)
        if uri:
            fig.add_layout_image(dict(source=uri, xref="x", yref="paper", x=i, y=-8 / plot_h, sizex=0.8,
                                      sizey=LOGO / plot_h, xanchor="center", yanchor="top",
                                      sizing="contain", layer="above"))
    return {"fully_commits": fig}


if __name__ == "__main__":
    save(figures())
