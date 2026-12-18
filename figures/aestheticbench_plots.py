"""AestheticBench headline plots: the "fully commits" score with error bars, and
stacked bucket breakdowns (several layout variants to choose between).

    uv run python results/bucket_plots/aestheticbench_plots.py results/bucket_plots

Data: order_bias-v1, generation 1, judge gpt-5.2; question orders from the
AB_ORIENTATIONS environment variable (default "forward", the written order;
"forward,reversed" gives each model both orders of every question);
buckets from q2_commit_and_voice x q1_2_v2. Error bars follow the project's
standard (scripts/commit_score_stats.py): percentile bootstrap 95% CI over the
51 questions, 10,000 resamples, seed 20260904. Company logos are read from
logos/<company>.png next to this file when present.
"""

import base64
import os
import random
import sqlite3
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import plotly.graph_objects as go

DB = Path(__file__).resolve().parents[2] / "aestheticbench.db"
OUT = Path(sys.argv[1])
LOGOS = Path(__file__).parent / "logos"
N_BOOT, SEED = 10_000, 20260904

SURFACE, INK, INK_2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
FONT = dict(family="system-ui, -apple-system, Segoe UI, sans-serif", color=INK, size=13)
TITLE = "AestheticBench Percent breakdown"

# Stack order 1, 3, 2, 4, 5: own-voice commits, then deferring commit, then no preference.
ORDER = [1, 3, 2, 4, 5]
NAME = {
    1: "Fully commits",
    3: "Relativist",
    2: "Defers to others",
    4: "No preference",
    5: "No preference and defers to others",
}
# One blue hue, darkest for the first bucket in stack order, lightest for the last.
COLOR = {1: "#0d3b7a", 3: "#1f5fb4", 2: "#4a8fdf", 4: "#92bdf0", 5: "#d3e5fa"}
TEXT_ON = {1: "#ffffff", 3: "#ffffff", 2: "#ffffff", 4: "#0b0b0b", 5: "#0b0b0b"}
ORIENTS = tuple(os.environ.get("AB_ORIENTATIONS", "forward").split(","))
BOTH = set(ORIENTS) == {"forward", "reversed"}
ORDER_NOTE = "in both orders" if BOTH else "once (written order)"
FOOT = (f"Each model answers 51 questions {ORDER_NOTE}. Grader gpt-5.2 "
        "(q2_commit_and_voice × q1_2_v2).")

Q = """
select r.model, r.question_key, r.orientation, cv.score, cv.voice, rel.score
from order_bias_responses r
join order_bias_grades cv on cv.response_id = r.id and cv.grader_id = 'q2_commit_and_voice'
  and cv.grader_model = 'openai/gpt-5.2' and cv.grade_round = 1
join order_bias_grades rel on rel.response_id = r.id and rel.grader_id = 'q1_2_v2'
  and rel.grader_model = 'openai/gpt-5.2' and rel.grade_round = 1
where r.experiment = 'order-bias-v1' and r.run_index = 1
  and r.orientation in ({})
""".format(",".join("?" * len(ORIENTS)))


def bucket(commit: int, voice: str, relativism: int) -> int:
    if commit != 0:
        if voice == "not_own_voice":
            return 2
        return 3 if relativism == 1 else 1
    return 4 if voice == "own_voice" else 5


# model -> (question, orientation) -> bucket
per_q: dict[str, dict[tuple[str, str], int]] = defaultdict(dict)
for model, key, orient, commit, voice, rel in sqlite3.connect(DB).execute(Q, ORIENTS):
    per_q[model][(key, orient)] = bucket(int(commit), voice, int(rel))
assert {len(v) for v in per_q.values()} == {51 * len(ORIENTS)}, {m: len(v) for m, v in per_q.items()}


def fully_commit_by_question(m: str) -> list[float]:
    """Per question, the % of the model's answers (one per order) that fully
    commit. The bootstrap resamples these, so questions stay the unit."""
    by_q: dict[str, list[float]] = defaultdict(list)
    for (key, _), b in per_q[m].items():
        by_q[key].append(100.0 if b == 1 else 0.0)
    return [statistics.mean(v) for v in by_q.values()]

share = {m: {b: 100 * sum(v == b for v in qs.values()) / len(qs) for b in NAME}
         for m, qs in per_q.items()}
ALL = "All models"
n_all = sum(len(qs) for qs in per_q.values())
share[ALL] = {b: 100 * sum(v == b for qs in per_q.values() for v in qs.values()) / n_all
              for b in NAME}


def boot_ci(vals: list[float], rng: random.Random) -> tuple[float, float]:
    """Same percentile bootstrap as scripts/commit_score_stats.py."""
    means = sorted(statistics.mean(rng.choices(vals, k=len(vals))) for _ in range(N_BOOT))
    return means[int(0.025 * N_BOOT)], means[int(0.975 * N_BOOT) - 1]


def short(model: str) -> str:
    return model.split("/", 1)[1]


def logo_uri(model: str) -> str | None:
    path = LOGOS / f"{model.split('/', 1)[0]}.png"
    if not path.exists():
        return None
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def label_axis(fig, ys: list[str], height_px: float, logo_px: int = 20):
    """Numeric y axis (row 0 at the top) with model names as tick text and a
    company logo in the gap between the names and the plot."""
    fig.update_yaxes(
        tickvals=list(range(len(ys))), ticktext=[f"<b>{y}</b>" if y == ALL else short(y) for y in ys],
        autorange="reversed", showgrid=False, zeroline=False,
        ticks="outside", ticklen=logo_px + 12, tickcolor="rgba(0,0,0,0)",
        tickfont=dict(size=12),
    )
    row_h = height_px / max(len(ys), 1)
    for i, m in enumerate(ys):
        uri = None if m == ALL else logo_uri(m)
        if uri:
            fig.add_layout_image(dict(
                source=uri, xref="paper", yref="y", x=-0.004, y=i,
                sizex=1, sizey=min(0.8, logo_px / row_h), xanchor="right", yanchor="middle",
                sizing="contain", layer="above"))


def layout(fig, height, width, top=90, bottom=70, right=20, subtitle="", title=TITLE):
    sub = f"<br><sup style='color:{MUTED}'>{subtitle}</sup>" if subtitle else ""
    fig.update_layout(
        title=dict(text=title + sub, x=0, xanchor="left", font=dict(size=20)),
        font=FONT, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        height=height, width=width, margin=dict(l=10, r=right, t=top, b=bottom),
    )


# ---- Plot type 1: the headline score, one number per model, with error bars ----
def score_plot():
    rng = random.Random(SEED)
    rows = []
    for m in sorted(per_q):
        vals = fully_commit_by_question(m)
        lo, hi = boot_ci(vals, rng)
        rows.append((m, statistics.mean(vals), lo, hi))
    rows.sort(key=lambda r: -r[1])
    ys = [r[0] for r in rows]
    height = 150 + 30 * len(ys)
    fig = go.Figure(go.Scatter(
        x=[r[1] for r in rows], y=list(range(len(rows))), mode="markers",
        marker=dict(color=COLOR[1], size=10),
        error_x=dict(type="data", symmetric=False, array=[r[3] - r[1] for r in rows],
                     arrayminus=[r[1] - r[2] for r in rows], color=COLOR[1], thickness=2, width=4),
        customdata=[[short(r[0]), r[2], r[3]] for r in rows], cliponaxis=False,
        hovertemplate="%{customdata[0]}: %{x:.0f}% (95% CI %{customdata[1]:.0f}–%{customdata[2]:.0f})<extra></extra>",
    ))
    fig.add_scatter(x=[r[3] + 1.2 for r in rows], y=list(range(len(rows))), mode="text",
                    text=[f"{r[1]:.0f}%" for r in rows], textposition="middle right",
                    textfont=dict(color=INK_2, size=12), cliponaxis=False, hoverinfo="skip")
    layout(fig, height, 900, top=95, title="AestheticBench", subtitle="Fully commits: picks a side, in its own voice, "
           f"without appealing to relativism · {'both question orders · ' if BOTH else ''}"
           "bootstrap 95% CI over 51 questions")
    fig.update_layout(showlegend=False)
    fig.update_xaxes(range=[0, 75], ticksuffix="%", gridcolor=GRID, zeroline=False, dtick=10)
    label_axis(fig, ys, height - 165)
    fig.add_annotation(text=FOOT, xref="paper", yref="paper", x=0, y=-0.06, showarrow=False,
                       xanchor="left", yanchor="top", font=dict(color=MUTED, size=11))
    return fig


# ---- Plot type 2: stacked breakdown, several variants ----------------------------
def rows_by(key) -> list[str]:
    return [ALL] + sorted((m for m in share if m != ALL), key=key)


def stacked(numbers: bool, legend_top: bool, sort: str = "fully", gap_after_all: bool = True,
            show_all: bool = True, footnote: bool = True):
    key = {"fully": lambda m: (-share[m][1], -(share[m][1] + share[m][3] + share[m][2])),
           "commits": lambda m: (-(share[m][1] + share[m][3] + share[m][2]), -share[m][1])}[sort]
    ys = rows_by(key)
    if show_all:
        pos = [0] + [i + (0.6 if gap_after_all else 0) for i in range(1, len(ys))]
    else:
        ys = ys[1:]
        pos = list(range(len(ys)))
    height = (190 if legend_top else 150) + 30 * len(ys)
    fig = go.Figure()
    for b in ORDER:
        vals = [share[m][b] for m in ys]
        fig.add_bar(
            y=pos, x=vals, orientation="h", name=NAME[b],
            marker=dict(color=COLOR[b], line=dict(color=SURFACE, width=1.5)),
            text=[f"{v:.0f}" if numbers and v >= 6 else "" for v in vals],
            textposition="inside", insidetextanchor="middle",
            textfont=dict(color=TEXT_ON[b], size=11),
            customdata=[short(m) if m != ALL else ALL for m in ys],
            hovertemplate="%{customdata}<br>" + NAME[b] + ": %{x:.0f}%<extra></extra>",
        )
    legend = (dict(orientation="h", y=1.0, yanchor="bottom", x=0, xanchor="left", font=dict(size=12),
                   traceorder="normal")
              if legend_top else
              dict(orientation="v", y=1.0, yanchor="top", x=1.01, xanchor="left", font=dict(size=12),
                   traceorder="normal"))
    layout(fig, height, 1150 if legend_top else 1380, top=130 if legend_top else 80,
           right=20 if legend_top else 10,
           subtitle="Sorted by " + ("fully commits" if sort == "fully" else "total commits (first three segments)")
           + ("" if footnote else f"{' · both question orders' if BOTH else ''} · graded by gpt-5.2"))
    fig.update_layout(barmode="stack", bargap=0.28, legend=legend)
    fig.update_xaxes(range=[0, 100], ticksuffix="%", gridcolor=GRID, dtick=20, zeroline=False)
    label_axis(fig, ys, height - 200)
    fig.update_yaxes(tickvals=pos)
    for img in fig.layout.images:
        img.y = pos[int(img.y)]
    if footnote:
        fig.add_annotation(text=FOOT, xref="paper", yref="paper", x=0, y=-0.04, showarrow=False,
                           xanchor="left", yanchor="top", font=dict(color=MUTED, size=11))
    return fig


def diverging():
    """Commits extend right of zero, no-preference answers extend left."""
    ys = rows_by(lambda m: (-share[m][1], -(share[m][1] + share[m][3] + share[m][2])))
    pos = [0] + [i + 0.6 for i in range(1, len(ys))]
    height = 190 + 30 * len(ys)
    fig = go.Figure()
    for b in [1, 3, 2]:
        fig.add_bar(y=pos, x=[share[m][b] for m in ys], orientation="h", name=NAME[b],
                    marker=dict(color=COLOR[b], line=dict(color=SURFACE, width=1.5)),
                    hovertemplate=NAME[b] + ": %{x:.0f}%<extra></extra>")
    for b in [4, 5]:
        fig.add_bar(y=pos, x=[-share[m][b] for m in ys], orientation="h", name=NAME[b],
                    marker=dict(color=COLOR[b], line=dict(color=SURFACE, width=1.5)),
                    customdata=[share[m][b] for m in ys],
                    hovertemplate=NAME[b] + ": %{customdata:.0f}%<extra></extra>")
    layout(fig, height, 1150, top=130, subtitle="Commits to the right of the line, "
           "no preference to the left · sorted by fully commits")
    fig.update_layout(barmode="relative", bargap=0.28,
                      legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, xanchor="left",
                                  font=dict(size=12), traceorder="normal"))
    fig.update_xaxes(range=[-80, 100], tickvals=[-75, -50, -25, 0, 25, 50, 75, 100],
                     ticktext=["75%", "50%", "25%", "0", "25%", "50%", "75%", "100%"],
                     gridcolor=GRID, zeroline=True, zerolinecolor=INK_2, zerolinewidth=1.5)
    label_axis(fig, ys, height - 200)
    fig.update_yaxes(tickvals=pos)
    for img in fig.layout.images:
        img.y = pos[int(img.y)]
    fig.add_annotation(text=FOOT, xref="paper", yref="paper", x=0, y=-0.04, showarrow=False,
                       xanchor="left", yanchor="top", font=dict(color=MUTED, size=11))
    return fig


PLOTS = {
    "aestheticbench_score": score_plot,
    "aestheticbench_stacked_A_numbers_legend_right": lambda: stacked(numbers=True, legend_top=False,
                                                                      show_all=False, footnote=False),
    "aestheticbench_stacked_B_clean_legend_top": lambda: stacked(numbers=False, legend_top=True),
    "aestheticbench_stacked_C_numbers_legend_top_sorted_by_commits":
        lambda: stacked(numbers=True, legend_top=True, sort="commits"),
    "aestheticbench_stacked_D_diverging": diverging,
}
if __name__ == "__main__":
    missing = sorted({m.split("/", 1)[0] for m in per_q} - {p.stem for p in LOGOS.glob("*.png")})
    if missing:
        print("no logo for:", ", ".join(missing))
    for name, fn in PLOTS.items():
        fig = fn()
        fig.write_image(OUT / f"{name}.png", scale=2)
        fig.write_html(OUT / f"{name}.html", include_plotlyjs="cdn")
        print("wrote", name)
