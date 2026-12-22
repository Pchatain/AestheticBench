"""Scaling trends: "fully commits" over time.

    uv run python figures/scaling_trends.py

Two figures:
  scaling_trends_release_date  every model, score against release date
  scaling_trends_lineages      (appendix) one panel per company with more than
                               one model, its models in release order (Anthropic
                               grouped by line: opus, sonnet, fable), with error bars

Release dates are OpenRouter listing dates (data/models.tsv); labs don't
publish training dates.
"""

import datetime as dt
from collections import defaultdict

import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scatter import FOOT, scatter
from style import (COLOR, FONT, GRADED_BY, GRID, INK_2, MUTED, PROVIDER, SURFACE, answers, company, logo_uri, models,
                   save, short)

from aestheticbench.buckets import FULLY_COMMITS, question_scores
from aestheticbench.error_bars import scores_with_ci

LINE_GAP = 0.7  # extra x space between model lines within one company


def line(m: str) -> str:
    """The model line within a company: Anthropic's opus / sonnet / fable;
    every other company here has a single line."""
    name = short(m)
    return name.split("-")[1] if name.startswith("claude-") else ""


def panel_name(m: str) -> str:
    """Model name without the family prefix the panel title already gives."""
    name = short(m)
    for prefix in ("claude-", "deepseek-", "gemini-"):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def lineages(scores, released) -> go.Figure:
    by_company: dict[str, list[str]] = defaultdict(list)
    for m in scores:
        by_company[company(m)].append(m)
    panels = sorted((c for c, ms in by_company.items() if len(ms) > 1), key=lambda c: (-len(by_company[c]), c))
    xpos: dict[str, float] = {}
    for c in panels:
        first: dict[str, str] = {}
        for m in sorted(by_company[c], key=lambda m: released[m]):
            first.setdefault(line(m), released[m])
        by_company[c].sort(key=lambda m: (first[line(m)], released[m]))
        x, prev = 0.0, None
        for m in by_company[c]:
            if prev is not None:
                x += 1 + (LINE_GAP if line(m) != line(prev) else 0)
            xpos[m], prev = x, m

    # The company with the most models gets a double-width panel so its labels fit.
    cols = 4
    cells = [(1, 1)] + [(1 + k // cols, 1 + k % cols) for k in range(2, len(panels) + 1)]
    n_rows = cells[-1][0]
    specs = [[None] * cols for _ in range(n_rows)]
    for r, col in cells:
        specs[r - 1][col - 1] = {}
    specs[0][0] = {"colspan": 2}
    fig = make_subplots(rows=n_rows, cols=cols, specs=specs, shared_yaxes=True, horizontal_spacing=0.035,
                        vertical_spacing=0.52 / n_rows, subplot_titles=[PROVIDER[c] for c in panels])
    color = COLOR[FULLY_COMMITS]
    for i, c in enumerate(panels):
        r, col = cells[i]
        ms = by_company[c]
        fig.add_scatter(
            x=[xpos[m] for m in ms], y=[scores[m][0] for m in ms], mode="markers", row=r, col=col,
            marker=dict(size=10, color=color), showlegend=False,
            error_y=dict(type="data", symmetric=False, array=[scores[m][2] - scores[m][0] for m in ms],
                         arrayminus=[scores[m][0] - scores[m][1] for m in ms], color=color, thickness=1.5, width=5),
            customdata=[[short(m), released[m], scores[m][1], scores[m][2]] for m in ms],
            hovertemplate="%{customdata[0]} (released %{customdata[1]})<br>fully commits %{y:.0f}% "
                          "(95% CI %{customdata[2]:.0f}–%{customdata[3]:.0f})<extra></extra>")
        fig.update_xaxes(row=r, col=col, tickangle=-40, tickfont=dict(size=10), showgrid=False, zeroline=False,
                         tickvals=[xpos[m] for m in ms], range=[-0.6, max(xpos[ms[-1]], 2) + 0.6],
                         ticktext=[f"{panel_name(m)}<br><span style='color:{MUTED}'>"
                                   f"{dt.date.fromisoformat(released[m]):%b %Y}</span>" for m in ms])
    for i, c in enumerate(panels):  # a logo beside each panel title
        ann = fig.layout.annotations[i]
        uri = logo_uri(by_company[c][0])
        if uri:
            fig.add_layout_image(dict(source=uri, xref="paper", yref="paper", x=ann.x - 0.004 - 0.0029 * len(ann.text),
                                      y=ann.y + 0.012, sizex=0.024, sizey=0.024, xanchor="right",
                                      yanchor="bottom", sizing="contain", layer="above"))
    fig.update_yaxes(range=[0, 75], ticksuffix="%", gridcolor=GRID, zeroline=False, dtick=10)
    fig.update_yaxes(title="Fully commits (%)", col=1)
    fig.update_annotations(font=dict(size=14, color=INK_2), yshift=6)
    fig.update_layout(
        title=dict(text="AestheticBench: model lineages"
                   f"<br><sup style='color:{MUTED}'>Fully commits by release date (Anthropic grouped by line) "
                   f"· 95% CI · {GRADED_BY}</sup>", x=0, xanchor="left", font=dict(size=20)),
        font=FONT, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        width=1500, height=160 + 400 * n_rows, margin=dict(l=70, r=20, t=120, b=40))
    return fig


def figures(rows=None) -> dict[str, go.Figure]:
    scores = scores_with_ci(question_scores(rows or answers()))
    released = {m: r["released"] for m, r in models().items()}
    dates = {m: dt.datetime.fromisoformat(released[m]) for m in scores}
    return {
        "scaling_trends_release_date": scatter(
            dates, {m: s[0] for m, s in scores.items()}, False, "Release date (OpenRouter listing date)",
            "Fully commits vs release date", FOOT, "%{x|%Y-%m-%d}"),
        "scaling_trends_lineages": lineages(scores, released),
    }


if __name__ == "__main__":
    save(figures())
