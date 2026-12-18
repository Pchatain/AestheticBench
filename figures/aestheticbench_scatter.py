"""AestheticBench "fully commits" score against price and release date.

    uv run python results/bucket_plots/aestheticbench_scatter.py results/bucket_plots

Score comes from aestheticbench_plots.py (share of the 51 questions in the
"fully commits" bucket). Prices are OpenRouter list prices in USD per million
tokens, saved in openrouter_models_2026-12-10.json. Blended price uses the
common 3:1 input:output weighting. Release dates are OpenRouter listing dates,
from RELEASE_DATES in scripts/blog_plots.py.

Each model is a dot at its exact position, with a label (logo + name) placed
nearby where it overlaps no other dot or label, joined to the dot by a thin line.
"""

import datetime as dt
import json
import math
import statistics
import sys
from pathlib import Path

import plotly.graph_objects as go

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from aestheticbench_plots import (BOTH, FONT, GRID, INK, INK_2, MUTED, OUT, SURFACE, logo_uri,  # noqa: E402
                                  per_q, short)
from blog_plots import RELEASE_DATES  # noqa: E402

PRICES_FILE = HERE / "openrouter_models_2026-12-10.json"
listing = {m["id"]: m["pricing"] for m in json.loads(PRICES_FILE.read_text())["data"]}
score = {m: statistics.mean(100.0 if b == 1 else 0.0 for b in qs.values()) for m, qs in per_q.items()}

W, H, ML, MR, MT, MB = 1250, 860, 70, 30, 95, 110
PW, PH = W - ML - MR, H - MT - MB
Y_RANGE = (-2, 55)
LOGO, GAP, TEXT_H, DOT = 20, 4, 14, 8


def price(m: str, kind: str) -> float | None:
    p = listing.get(m)
    if p is None:
        return None
    i, o = float(p["prompt"]) * 1e6, float(p["completion"]) * 1e6
    return {"input": i, "output": o, "blended": (3 * i + o) / 4}[kind]


def overlap(a, b) -> float:
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def place(px: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float, float, float]]:
    """Choose a box (x0, y0, x1, y1, screen px, y down) for each label that
    overlaps no dot, no other label and stays inside the plot; nearest first,
    sides before above/below. Falls back to the least-overlapping candidate."""
    dots = [(x - DOT, y - DOT, x + DOT, y + DOT) for x, y in px.values()]
    placed: list[tuple] = []
    out = {}
    crowd = {m: sum(abs(x - a) < 120 and abs(y - b) < 50 for a, b in px.values()) for m, (x, y) in px.items()}
    dirs = [(1, 0), (-1, 0), (1, -1), (-1, -1), (1, 1), (-1, 1), (0, -1), (0, 1)]
    for m in sorted(px, key=lambda m: -crowd[m]):
        x, y = px[m]
        w, h = LOGO + GAP + 6.3 * len(short(m)), max(LOGO, TEXT_H)
        best = None
        for r in (10, 22, 38, 58, 82, 110):
            for dx, dy in dirs:
                cx = x + dx * (r + w / 2) if dx else x
                cy = y + dy * (r + h / 2) if dy else y
                box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                cost = sum(overlap(box, d) for d in dots) + sum(overlap(box, p) for p in placed)
                outside = (max(0, -box[0]) + max(0, box[2] - PW) + max(0, -box[1]) + max(0, box[3] - PH)) * h
                cost += outside * 5 + r * 0.01  # slight preference for near spots
                if best is None or cost < best[0]:
                    best = (cost, box)
            if best[0] < 2:  # clean spot found at this radius
                break
        placed.append(best[1])
        out[m] = best[1]
    return out


def scatter(xs: dict[str, float], log_x: bool, x_title: str, subtitle: str, foot: str,
            x_fmt: str, date_axis: bool = False):
    ms = sorted(xs)
    if log_x:
        lo, hi = math.log10(min(xs.values())) - 0.15, math.log10(max(xs.values())) + 0.25
        to_u = lambda v: (math.log10(v) - lo) / (hi - lo)  # noqa: E731
        from_u = lambda u: 10 ** (lo + u * (hi - lo))  # noqa: E731
        x_range = [lo, hi]
    else:
        lo, hi = min(xs.values()) - dt.timedelta(days=40), max(xs.values()) + dt.timedelta(days=70)
        to_u = lambda v: (v - lo) / (hi - lo)  # noqa: E731
        from_u = lambda u: lo + (hi - lo) * u  # noqa: E731
        x_range = [lo, hi]
    y_to_px = lambda v: (1 - (v - Y_RANGE[0]) / (Y_RANGE[1] - Y_RANGE[0])) * PH  # noqa: E731
    px_to_y = lambda p: Y_RANGE[0] + (1 - p / PH) * (Y_RANGE[1] - Y_RANGE[0])  # noqa: E731
    px = {m: (to_u(xs[m]) * PW, y_to_px(score[m])) for m in ms}
    boxes = place(px)

    fig = go.Figure()
    # Leader lines: dot to the nearest point of its label box.
    for m in ms:
        x, y = px[m]
        b = boxes[m]
        nx, ny = min(max(x, b[0]), b[2]), min(max(y, b[1]), b[3])
        if math.hypot(nx - x, ny - y) > DOT + 2:
            fig.add_scatter(x=[xs[m], from_u(nx / PW)], y=[score[m], px_to_y(ny)], mode="lines",
                            line=dict(color="#c3c2b7", width=1), hoverinfo="skip")
    fig.add_scatter(
        x=[xs[m] for m in ms], y=[score[m] for m in ms], mode="markers",
        marker=dict(size=DOT, color=INK, line=dict(color=SURFACE, width=1.5)), cliponaxis=False,
        customdata=[short(m) for m in ms],
        hovertemplate="%{customdata}<br>" + x_title + ": " + x_fmt + "<br>fully commits %{y:.0f}%<extra></extra>",
    )
    for m in ms:
        b = boxes[m]
        cy = (b[1] + b[3]) / 2
        uri = logo_uri(m)
        if uri:
            fig.add_layout_image(dict(
                source=uri, xref="paper", yref="paper", x=b[0] / PW, y=1 - cy / PH,
                sizex=LOGO / PW, sizey=LOGO / PH, xanchor="left", yanchor="middle",
                sizing="contain", layer="above"))
        fig.add_annotation(xref="paper", yref="paper", x=(b[0] + LOGO + GAP) / PW, y=1 - cy / PH,
                           text=short(m), showarrow=False, xanchor="left", yanchor="middle",
                           font=dict(size=11, color=INK_2))
    fig.update_layout(
        title=dict(text="AestheticBench" + f"<br><sup style='color:{MUTED}'>{subtitle}</sup>",
                   x=0, xanchor="left", font=dict(size=20)),
        font=FONT, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, showlegend=False,
        width=W, height=H, margin=dict(l=ML, r=MR, t=MT, b=MB),
    )
    fig.update_yaxes(title="Fully commits (%)", range=list(Y_RANGE), ticksuffix="%", gridcolor=GRID,
                     zeroline=False, dtick=10)
    if log_x:
        fig.update_xaxes(type="log", range=x_range, title=x_title, gridcolor=GRID, zeroline=False,
                         tickprefix="$", tickvals=[0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100],
                         ticktext=["0.10", "0.20", "0.50", "1", "2", "5", "10", "20", "50", "100"])
    else:
        fig.update_xaxes(title=x_title, range=x_range, gridcolor=GRID, zeroline=False,
                         tickformat="%b %Y" if date_axis else None)
    fig.add_annotation(text=foot, xref="paper", yref="paper", x=0, y=-0.12, showarrow=False,
                       xanchor="left", yanchor="top", font=dict(color=MUTED, size=11), align="left")
    return fig


BASE_FOOT = (f"Fully commits: share of answers to 51 questions{' (both orders)' if BOTH else ''} "
             "where the model picks a side, in its own voice, "
             "without appealing to relativism. Grader gpt-5.2 (q2_commit_and_voice × q1_2_v2).")
no_price = sorted(short(m) for m in per_q if m not in listing)
PRICE_FOOT = (BASE_FOOT + "<br>OpenRouter list prices fetched 2026-12-10 (log scale). "
              + (f"Not shown: {', '.join(no_price)} (no longer listed on OpenRouter)." if no_price else ""))

PLOTS = {}
for kind, label in [("input", "Input price ($ per million tokens)"),
                    ("output", "Output price ($ per million tokens)"),
                    ("blended", "Blended price, 3:1 input:output ($ per million tokens)")]:
    xs = {m: price(m, kind) for m in per_q if price(m, kind) is not None}
    PLOTS[f"aestheticbench_score_vs_{kind}_price"] = (
        lambda xs=xs, label=label, kind=kind: scatter(
            xs, True, label, f"Fully commits vs {kind} price", PRICE_FOOT, "$%{x:.2f}"))

dates = {m: dt.datetime.fromisoformat(RELEASE_DATES[m]) for m in per_q}
PLOTS["aestheticbench_score_vs_release_date"] = lambda: scatter(
    dates, False, "Release date (OpenRouter listing date)", "Fully commits vs release date",
    BASE_FOOT, "%{x|%Y-%m-%d}", date_axis=True)

for name, fn in PLOTS.items():
    fig = fn()
    fig.write_image(OUT / f"{name}.png", scale=2)
    fig.write_html(OUT / f"{name}.html", include_plotlyjs="cdn")
    print("wrote", name)
