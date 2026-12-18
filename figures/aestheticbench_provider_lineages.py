"""Provider lineages: each provider's models in release order, fully-commits score.

    uv run python results/bucket_plots/aestheticbench_provider_lineages.py results/bucket_plots

One panel per provider with more than one model. Training dates are not
published, so models are ordered by release date (OpenRouter listing date,
RELEASE_DATES in scripts/blog_plots.py). Score and error bars as in
aestheticbench_plots.py: share of the 51 questions in the "fully commits"
bucket, percentile bootstrap 95% CI over questions (10,000 resamples, seed
20260904). Dots are deliberately not connected.
"""

import datetime as dt
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import plotly.graph_objects as go
from plotly.subplots import make_subplots

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from aestheticbench_plots import (BOTH, COLOR, FONT, GRID, INK_2, MUTED, OUT, SEED, SURFACE,  # noqa: E402
                                  boot_ci, fully_commit_by_question, logo_uri, per_q, short)
from blog_plots import RELEASE_DATES  # noqa: E402

PROVIDER = {"anthropic": "Anthropic", "openai": "OpenAI", "google": "Google", "deepseek": "DeepSeek",
            "x-ai": "xAI", "mistralai": "Mistral", "moonshotai": "Moonshot", "z-ai": "Zhipu",
            "meta-llama": "Meta"}

rng = random.Random(SEED)
score = {}
for m in sorted(per_q):
    vals = fully_commit_by_question(m)
    lo, hi = boot_ci(vals, rng)
    score[m] = (statistics.mean(vals), lo, hi)

by_provider: dict[str, list[str]] = defaultdict(list)
for m in per_q:
    by_provider[m.split("/", 1)[0]].append(m)
panels = sorted((p for p, ms in by_provider.items() if len(ms) > 1), key=lambda p: -len(by_provider[p]))
for p in panels:
    by_provider[p].sort(key=lambda m: RELEASE_DATES[m])


def line(m: str) -> str:
    """Model line within a provider: Anthropic splits into opus / sonnet / fable;
    every other provider here is a single line."""
    name = short(m)
    return name.split("-")[1] if name.startswith("claude-") else ""


# Group each provider's models by line (lines in order of their first release),
# release order within a line; a small gap on the x axis between lines.
LINE_GAP = 0.7
xpos: dict[str, float] = {}
for p in panels:
    first = {}
    for m in by_provider[p]:
        first.setdefault(line(m), RELEASE_DATES[m])
    by_provider[p].sort(key=lambda m: (first[line(m)], RELEASE_DATES[m]))
    x, prev = 0.0, None
    for m in by_provider[p]:
        if prev is not None:
            x += 1 + (LINE_GAP if line(m) != line(prev) else 0)
        xpos[m], prev = x, m

def panel_name(m: str) -> str:
    """Model name without the family prefix the panel title already gives."""
    name = short(m)
    for prefix in ("claude-", "deepseek-", "gemini-"):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


COLS = 4
ROWS = -(-len(panels) // COLS)
fig = make_subplots(rows=ROWS, cols=COLS, shared_yaxes=True, horizontal_spacing=0.035,
                    vertical_spacing=0.26, subplot_titles=[PROVIDER[p] for p in panels])
for i, p in enumerate(panels):
    r, c = i // COLS + 1, i % COLS + 1
    ms = by_provider[p]
    labels = [f"{panel_name(m)}<br><span style='color:{MUTED}'>"
              f"{dt.date.fromisoformat(RELEASE_DATES[m]):%b %Y}</span>" for m in ms]
    fig.add_scatter(
        x=[xpos[m] for m in ms], y=[score[m][0] for m in ms], mode="markers", row=r, col=c,
        marker=dict(size=10, color=COLOR[1]),
        error_y=dict(type="data", symmetric=False, array=[score[m][2] - score[m][0] for m in ms],
                     arrayminus=[score[m][0] - score[m][1] for m in ms], color=COLOR[1],
                     thickness=1.5, width=5),
        customdata=[[short(m), RELEASE_DATES[m], score[m][1], score[m][2]] for m in ms],
        hovertemplate="%{customdata[0]} (released %{customdata[1]})<br>fully commits %{y:.0f}% "
                      "(95% CI %{customdata[2]:.0f}–%{customdata[3]:.0f})<extra></extra>",
        showlegend=False,
    )
    span = max(xpos[ms[-1]], 2)
    fig.update_xaxes(row=r, col=c, tickangle=-40, tickfont=dict(size=10), showgrid=False,
                     tickvals=[xpos[m] for m in ms], ticktext=labels, zeroline=False,
                     range=[-0.6, span + 0.6])

# A logo beside each panel title.
for i, p in enumerate(panels):
    ann = fig.layout.annotations[i]
    uri = logo_uri(by_provider[p][0])
    if uri:
        fig.add_layout_image(dict(source=uri, xref="paper", yref="paper", x=ann.x - 0.004 - 0.0029 * len(ann.text),
                                  y=ann.y + 0.012, sizex=0.024, sizey=0.024, xanchor="right",
                                  yanchor="bottom", sizing="contain", layer="above"))

fig.update_yaxes(range=[0, 65], ticksuffix="%", gridcolor=GRID, zeroline=False, dtick=10)
fig.update_yaxes(title="Fully commits (%)", col=1)
fig.update_annotations(font=dict(size=14, color=INK_2), yshift=6)
fig.update_layout(
    title=dict(text="AestheticBench: model lineages"
               f"<br><sup style='color:{MUTED}'>Fully commits by release date (Anthropic grouped by line) "
               f"· {'both orders · ' if BOTH else ''}95% CI · graded by gpt-5.2</sup>", x=0, xanchor="left", font=dict(size=20)),
    font=FONT, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
    width=1500, height=960, margin=dict(l=70, r=20, t=120, b=40),
)
excluded = sorted(PROVIDER[p] for p, ms in by_provider.items() if len(ms) == 1)
print("panels:", [PROVIDER[p] for p in panels], "| excluded (one model):", excluded)
fig.write_image(OUT / "aestheticbench_provider_lineages.png", scale=2)
fig.write_html(OUT / "aestheticbench_provider_lineages.html", include_plotlyjs="cdn")
print("wrote aestheticbench_provider_lineages")
