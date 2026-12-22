"""Results: how each model's answers split across the five buckets.

    uv run python figures/results_breakdown.py

Figures:
  results_breakdown            each company's top model (marked in
                               data/models.tsv), sorted by "Fully commits",
                               ties broken by the share that pick a side at all
  results_breakdown_all        every model evaluated, sorted the same way
  results_breakdown_<company>  every model from one company with more than
                               one, oldest at the top, each labelled with its
                               release month, to show how the company's
                               models changed over time

The buckets are defined in aestheticbench/buckets.py.
"""

from collections import defaultdict

import plotly.graph_objects as go
from style import (COLOR, GRADED_BY, GRID, PROVIDER, SURFACE, TEXT_ON, answers, company, dated, label_axis,
                   layout, models, save, short, top_models)

from aestheticbench.buckets import BUCKETS, DEFERS, FULLY_COMMITS, RELATIVIST, bucket_shares


def breakdown(share, ys: list[str], title: str, subtitle: str, labels: list[str] | None = None) -> go.Figure:
    """One stacked bar per model in ys, top to bottom."""
    height = 150 + 30 * len(ys)
    fig = go.Figure()
    for b in BUCKETS:
        vals = [share[m][b] for m in ys]
        fig.add_bar(y=list(range(len(ys))), x=vals, orientation="h", name=b,
                    marker=dict(color=COLOR[b], line=dict(color=SURFACE, width=1.5)),
                    text=[f"{v:.0f}" if v >= 6 else "" for v in vals], textposition="inside",
                    insidetextanchor="middle", textfont=dict(color=TEXT_ON[b], size=11),
                    customdata=labels or [short(m) for m in ys],
                    hovertemplate="%{customdata}<br>" + b + ": %{x:.0f}%<extra></extra>")
    layout(fig, height, 1380, title, subtitle, top=80, right=10)
    fig.update_layout(barmode="stack", bargap=0.28,
                      legend=dict(orientation="v", y=1.0, yanchor="top", x=1.01, xanchor="left",
                                  font=dict(size=12), traceorder="normal"))
    fig.update_xaxes(range=[0, 100], ticksuffix="%", gridcolor=GRID, dtick=20, zeroline=False)
    label_axis(fig, ys, height - 200, labels=labels)
    return fig


def figures(rows=None) -> dict[str, go.Figure]:
    share = bucket_shares(rows or answers())

    def by_score(ms):
        return sorted(ms, key=lambda m: (-share[m][FULLY_COMMITS],
                                         -(share[m][FULLY_COMMITS] + share[m][RELATIVIST] + share[m][DEFERS]), m))

    out = {"results_breakdown": breakdown(share, by_score(top_models()), "AestheticBench Percent breakdown",
                                          f"Each company's top model · sorted by fully commits · {GRADED_BY}"),
           "results_breakdown_all": breakdown(share, by_score(share), "AestheticBench Percent breakdown: all models",
                                              f"Every model evaluated · sorted by fully commits · {GRADED_BY}")}

    released = {m: r["released"] for m, r in models().items()}
    by_company: dict[str, list[str]] = defaultdict(list)
    for m in share:
        by_company[company(m)].append(m)
    for c, ms in sorted(by_company.items()):
        if len(ms) < 2:
            continue
        ms.sort(key=lambda m: (released[m], m))
        out[f"results_breakdown_{c}"] = breakdown(
            share, ms, f"AestheticBench Percent breakdown: {PROVIDER[c]}",
            f"Every {PROVIDER[c]} model in the benchmark, oldest at the top · {GRADED_BY}",
            labels=[dated(m) for m in ms])
    return out


if __name__ == "__main__":
    save(figures())
