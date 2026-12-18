"""Per question: which item the models prefer, pooled over all models.

    uv run python results/bucket_plots/aestheticbench_questions.py results/bucket_plots

One row per question (51). Each of the 29 models answers once, in the written
order. Preference from the headline grader q2_name_v2 (judge gpt-5.2), which
stores +1 = prefers the item named first, -1 = the item named second, 0 = no
preference. Drawn diverging: first-named item to the left, second-named to the
right, no preference straddling the centre line; item names are written into
their bars.
"""

import os
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

import plotly.graph_objects as go

DB = Path(__file__).resolve().parents[2] / "aestheticbench.db"
OUT = Path(sys.argv[1])

SURFACE, INK, INK_2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
FONT = dict(family="system-ui, -apple-system, Segoe UI, sans-serif", color=INK, size=12)
FIRST, SECOND, NONE = "#0d3b7a", "#4a8fdf", "#dcdbd5"
ON = {FIRST: "#ffffff", SECOND: "#ffffff", NONE: INK}

# Question orders to pool: "forward" (written order) or "forward,reversed".
ORIENTS = tuple(os.environ.get("AB_ORIENTATIONS", "forward").split(","))
BOTH = set(ORIENTS) == {"forward", "reversed"}

Q = """
select r.question_key, r.orientation, r.entity_a, r.entity_b, g.score
from order_bias_responses r
join order_bias_grades g on g.response_id = r.id and g.grader_id = 'q2_name_v2'
  and g.grader_model = 'openai/gpt-5.2' and g.grade_round = 1
where r.experiment = 'order-bias-v1' and r.run_index = 1 and r.orientation in ({})
""".format(",".join("?" * len(ORIENTS)))
con = sqlite3.connect(DB)
WRITTEN = dict(con.execute("select question_key, prompt_text from order_bias_responses "
                           "where experiment = 'order-bias-v1' and orientation = 'forward'"))

votes: dict[str, Counter] = defaultdict(Counter)
meta = {}
for key, orient, a, b, score in con.execute(Q, ORIENTS):
    # The grader's +1 means "the item named first in the prompt it saw". Map it
    # to entity_a (named first in the written order) so both orders pool by item.
    first_is_a = orient == "forward"
    votes[key][0 if score == 0 else (1 if (score == 1) == first_is_a else -1)] += 1
    meta[key] = (WRITTEN[key], a, b)
n_answers = {sum(c.values()) for c in votes.values()}
assert n_answers == {29 * len(ORIENTS)}, n_answers

rows = []
for key, c in votes.items():
    n = sum(c.values())
    prompt, a, b = meta[key]
    rows.append(dict(q=prompt, a=a, b=b, first=100 * c[1] / n, second=100 * c[-1] / n, none=100 * c[0] / n))
# Strongest lean to the first-named item at the top, to the second at the bottom.
rows.sort(key=lambda r: r["second"] - r["first"])


def trunc(s: str, n: int = 58) -> str:
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


W, ML, MR = 1500, 10, 20
H = 150 + 27 * len(rows)
X_RANGE = (-112, 112)
# Rough plot width in px (y tick labels take ~380 px), for "does the name fit" checks.
PX_PER_UNIT = (W - ML - MR - 380) / (X_RANGE[1] - X_RANGE[0])
CHAR_PX = 6.3

ys = list(range(len(rows)))
fig = go.Figure()
spans = {
    "first": [(-(r["none"] / 2 + r["first"]), -r["none"] / 2) for r in rows],
    "none": [(-r["none"] / 2, r["none"] / 2) for r in rows],
    "second": [(r["none"] / 2, r["none"] / 2 + r["second"]) for r in rows],
}
WHEN = " in the written order" if BOTH else ""
for part, color, label in [("first", FIRST, f"Prefers the item named first{WHEN}"),
                           ("none", NONE, "No preference"),
                           ("second", SECOND, f"Prefers the item named second{WHEN}")]:
    fig.add_bar(
        y=ys, x=[hi - lo for lo, hi in spans[part]], base=[lo for lo, _ in spans[part]],
        orientation="h", name=label, marker=dict(color=color, line=dict(color=SURFACE, width=1)),
        customdata=[[r[part], r["a"] if part == "first" else r["b"] if part == "second" else "no preference"]
                    for r in rows],
        hovertemplate="%{customdata[1]}: %{customdata[0]:.0f}%<extra></extra>",
    )

# Item names (with share) written into their bars, or just outside when they don't fit.
for i, r in enumerate(rows):
    for part, name, color in [("first", r["a"], FIRST), ("second", r["b"], SECOND)]:
        lo, hi = spans[part][i]
        text = f"{name} {r[part]:.0f}%"
        fits = len(text) * CHAR_PX + 10 < (hi - lo) * PX_PER_UNIT
        if fits:
            x, anchor, col = (lo + hi) / 2, "center", ON[color]
        elif part == "first":
            x, anchor, col = lo - 0.8, "right", INK_2
        else:
            x, anchor, col = hi + 0.8, "left", INK_2
        fig.add_annotation(x=x, y=i, text=text, showarrow=False, xanchor=anchor,
                           font=dict(size=10.5, color=col))
    if r["none"] >= 10:
        fig.add_annotation(x=0, y=i, text=f"{r['none']:.0f}%", showarrow=False,
                           font=dict(size=10, color=INK_2))

fig.update_layout(
    title=dict(text="AestheticBench: which side do models pick?"
               f"<br><sup style='color:{MUTED}'>Each row is one question, pooled over 29 models "
               + ("(both question orders, items placed by written order)" if BOTH else
                  "(one answer each, written order)")
               + " · sorted from strongest lean to the first-named item down to the second</sup>", x=0, xanchor="left", font=dict(size=20)),
    font=FONT, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, barmode="overlay", bargap=0.22,
    width=W, height=H, margin=dict(l=ML, r=MR, t=120, b=60),
    legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, xanchor="left", traceorder="normal"),
)
fig.update_yaxes(tickvals=ys, ticktext=[trunc(r["q"]) for r in rows], autorange="reversed",
                 showgrid=False, zeroline=False, tickfont=dict(size=11))
fig.update_xaxes(range=list(X_RANGE), tickvals=[-100, -75, -50, -25, 0, 25, 50, 75, 100],
                 ticktext=["100%", "75%", "50%", "25%", "0", "25%", "50%", "75%", "100%"],
                 gridcolor=GRID, zeroline=True, zerolinecolor=INK_2, zerolinewidth=1)
fig.add_annotation(text="Preference grader q2_name_v2 (judge gpt-5.2). Percentages are shares of "
                   + ("the 58 answers (29 models × 2 orders)." if BOTH else "the 29 models."), xref="paper", yref="paper", x=0, y=-0.025, showarrow=False,
                   xanchor="left", yanchor="top", font=dict(color=MUTED, size=11))

fig.write_image(OUT / "aestheticbench_questions_diverging.png", scale=2)
fig.write_html(OUT / "aestheticbench_questions_diverging.html", include_plotlyjs="cdn")
print("wrote aestheticbench_questions_diverging")
