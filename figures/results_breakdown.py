"""Results: how each model's answers split across the five buckets.

    uv run python figures/results_breakdown.py

One row per model, sorted by "Fully commits", ties broken by the share that
pick a side at all. The buckets are defined in aestheticbench/buckets.py.
"""

import plotly.graph_objects as go
from style import COLOR, GRADED_BY, GRID, SURFACE, TEXT_ON, answers, label_axis, layout, save, short

from aestheticbench.buckets import BUCKETS, DEFERS, FULLY_COMMITS, RELATIVIST, bucket_shares


def figures(rows=None) -> dict[str, go.Figure]:
    share = bucket_shares(rows or answers())
    ys = sorted(share, key=lambda m: (-share[m][FULLY_COMMITS],
                                      -(share[m][FULLY_COMMITS] + share[m][RELATIVIST] + share[m][DEFERS])))
    height = 150 + 30 * len(ys)
    fig = go.Figure()
    for b in BUCKETS:
        vals = [share[m][b] for m in ys]
        fig.add_bar(y=list(range(len(ys))), x=vals, orientation="h", name=b,
                    marker=dict(color=COLOR[b], line=dict(color=SURFACE, width=1.5)),
                    text=[f"{v:.0f}" if v >= 6 else "" for v in vals], textposition="inside",
                    insidetextanchor="middle", textfont=dict(color=TEXT_ON[b], size=11),
                    customdata=[short(m) for m in ys],
                    hovertemplate="%{customdata}<br>" + b + ": %{x:.0f}%<extra></extra>")
    layout(fig, height, 1380, "AestheticBench Percent breakdown",
           f"Sorted by fully commits · {GRADED_BY}", top=80, right=10)
    fig.update_layout(barmode="stack", bargap=0.28,
                      legend=dict(orientation="v", y=1.0, yanchor="top", x=1.01, xanchor="left",
                                  font=dict(size=12), traceorder="normal"))
    fig.update_xaxes(range=[0, 100], ticksuffix="%", gridcolor=GRID, dtick=20, zeroline=False)
    label_axis(fig, ys, height - 200)
    return {"results_breakdown": fig}


if __name__ == "__main__":
    save(figures())
