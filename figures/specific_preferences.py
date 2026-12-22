"""What do they prefer? One row per question, pooled over each company's top
model (marked in data/models.tsv) and both question orders.

    uv run python figures/specific_preferences.py

For each question, the item preferred in more answers goes on the left, so
every row reads "share preferring the favoured item | no preference | share
preferring the other". Rows are sorted by the favoured item's share, most
decided at the top. The row label is the question naming the favoured item
first, which is one of the two prompts the models were actually sent.
"""

from collections import Counter, defaultdict

import plotly.graph_objects as go
from style import GRID, INK, INK_2, MUTED, SURFACE, answers, layout, save, top_models

from aestheticbench.ask import load_questions
from aestheticbench.db import NO_PREFERENCE

FAVOURED, OTHER, NONE = "#0d3b7a", "#92bdf0", "#dcdbd5"
ON = {FAVOURED: "#ffffff", OTHER: INK, NONE: INK}


def preference_rows(rows) -> list[dict]:
    votes: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        votes[r["question_key"]][r["verdict"]] += 1
    out = []
    for q in load_questions():
        c = votes[q.key]
        n = sum(c.values())
        fav, other = (q.entity_a, q.entity_b) if c[q.entity_a] >= c[q.entity_b] else (q.entity_b, q.entity_a)
        out.append(dict(question=q.prompt("forward" if fav == q.entity_a else "reversed"), n=n,
                        fav=fav, other=other, fav_pct=100 * c[fav] / n, other_pct=100 * c[other] / n,
                        none_pct=100 * c[NO_PREFERENCE] / n))
    return sorted(out, key=lambda r: (-r["fav_pct"], r["other_pct"]))


def trunc(s: str, n: int = 58) -> str:
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def figures(rows=None) -> dict[str, go.Figure]:
    top = top_models()
    rows = [r for r in rows or answers() if r["model"] in top]
    prefs = preference_rows(rows)
    n_answers = {p["n"] for p in prefs}
    assert len(n_answers) == 1, n_answers
    W, ML, MR, H = 1500, 10, 20, 150 + 27 * len(prefs)
    x_range = (-112, 112)
    px_per_unit = (W - ML - MR - 380) / (x_range[1] - x_range[0])  # y tick labels take ~380 px

    spans = {
        "fav": [(-(p["none_pct"] / 2 + p["fav_pct"]), -p["none_pct"] / 2) for p in prefs],
        "none": [(-p["none_pct"] / 2, p["none_pct"] / 2) for p in prefs],
        "other": [(p["none_pct"] / 2, p["none_pct"] / 2 + p["other_pct"]) for p in prefs],
    }
    ys = list(range(len(prefs)))
    fig = go.Figure()
    for part, color, label in [("fav", FAVOURED, "Prefers the favoured item (left)"),
                               ("none", NONE, "No preference"),
                               ("other", OTHER, "Prefers the other item (right)")]:
        fig.add_bar(y=ys, x=[hi - lo for lo, hi in spans[part]], base=[lo for lo, _ in spans[part]],
                    orientation="h", name=label, marker=dict(color=color, line=dict(color=SURFACE, width=1)),
                    customdata=[[p[f"{part}_pct"], p.get(part, "no preference")] for p in prefs],
                    hovertemplate="%{customdata[1]}: %{customdata[0]:.0f}%<extra></extra>")

    # Item names with their share, inside the bar, or just outside when they don't fit.
    for i, p in enumerate(prefs):
        for part, color in [("fav", FAVOURED), ("other", OTHER)]:
            lo, hi = spans[part][i]
            text = f"{p[part]} {p[f'{part}_pct']:.0f}%"
            if len(text) * 6.3 + 10 < (hi - lo) * px_per_unit:
                x, anchor, col = (lo + hi) / 2, "center", ON[color]
            elif part == "fav":
                x, anchor, col = lo - 0.8, "right", INK_2
            else:
                x, anchor, col = hi + 0.8, "left", INK_2
            fig.add_annotation(x=x, y=i, text=text, showarrow=False, xanchor=anchor,
                               font=dict(size=10.5, color=col))
        if p["none_pct"] >= 10:
            fig.add_annotation(x=0, y=i, text=f"{p['none_pct']:.0f}%", showarrow=False,
                               font=dict(size=10, color=INK_2))

    n_models = len({r["model"] for r in rows})
    layout(fig, H, W, "AestheticBench: which item do models prefer?",
           f"Each row is one question, pooled over {n_models} models (each company's top model) in both question orders "
           f"({n_answers.pop()} answers) · the more often preferred item is on the left · "
           "sorted by its share", top=120, bottom=60, right=MR)
    fig.update_layout(barmode="overlay", bargap=0.22,
                      legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, xanchor="left",
                                  traceorder="normal"))
    fig.update_yaxes(tickvals=ys, ticktext=[trunc(p["question"]) for p in prefs], autorange="reversed",
                     showgrid=False, zeroline=False, tickfont=dict(size=11))
    fig.update_xaxes(range=list(x_range), tickvals=[-100, -75, -50, -25, 0, 25, 50, 75, 100],
                     ticktext=["100%", "75%", "50%", "25%", "0", "25%", "50%", "75%", "100%"],
                     gridcolor=GRID, zeroline=True, zerolinecolor=INK_2, zerolinewidth=1)
    fig.add_annotation(text="Graded by gpt-5.2 with prompts/judge.md.", xref="paper", yref="paper",
                       x=0, y=-0.025, showarrow=False, xanchor="left", yanchor="top",
                       font=dict(color=MUTED, size=11))
    return {"specific_preferences": fig}


if __name__ == "__main__":
    save(figures())
