"""A scatter of each model's "fully commits" score against some x value, used
by cost.py and scaling_trends.py.

Each model is a dot at its exact position, with a label (logo and name) placed
nearby where it overlaps no other dot or label, joined to the dot by a thin
line when it had to move away.
"""

from __future__ import annotations

import datetime as dt
import math

import plotly.graph_objects as go
from style import FONT, GRID, INK, INK_2, MUTED, SURFACE, logo_uri, short

W, H, ML, MR, MT, MB = 1250, 860, 70, 30, 95, 110
PW, PH = W - ML - MR, H - MT - MB
Y_RANGE = (-2, 65)
LOGO, GAP, TEXT_H, DOT = 20, 4, 14, 8
FOOT = ("Fully commits: share of answers to 51 questions (both orders) where the model picks a side, "
        "in its own voice, without appealing to relativism. Graded by gpt-5.2.")


def _overlap(a, b) -> float:
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def place(px: dict[str, tuple[float, float]]) -> dict[str, tuple[float, float, float, float]]:
    """A box (x0, y0, x1, y1, in screen pixels, y down) for each label that
    overlaps no dot or other label and stays inside the plot. Crowded points
    are placed first; nearer spots, and the sides, are tried first. Falls back
    to the least-overlapping spot."""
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
                cost = sum(_overlap(box, d) for d in dots) + sum(_overlap(box, p) for p in placed)
                outside = (max(0, -box[0]) + max(0, box[2] - PW) + max(0, -box[1]) + max(0, box[3] - PH)) * h
                cost += outside * 5 + r * 0.01
                if best is None or cost < best[0]:
                    best = (cost, box)
            if best[0] < 2:  # a clean spot at this distance
                break
        placed.append(best[1])
        out[m] = best[1]
    return out


def scatter(xs: dict, score: dict[str, float], log_x: bool, x_title: str, subtitle: str,
            foot: str, x_fmt: str) -> go.Figure:
    """xs: model -> x value (a price, or a date). score: model -> fully commits %."""
    ms = sorted(xs)
    if log_x:
        lo, hi = math.log10(min(xs.values())) - 0.15, math.log10(max(xs.values())) + 0.25
        to_u = lambda v: (math.log10(v) - lo) / (hi - lo)  # noqa: E731
        from_u = lambda u: 10 ** (lo + u * (hi - lo))  # noqa: E731
    else:
        lo, hi = min(xs.values()) - dt.timedelta(days=40), max(xs.values()) + dt.timedelta(days=70)
        to_u = lambda v: (v - lo) / (hi - lo)  # noqa: E731
        from_u = lambda u: lo + (hi - lo) * u  # noqa: E731
    y_to_px = lambda v: (1 - (v - Y_RANGE[0]) / (Y_RANGE[1] - Y_RANGE[0])) * PH  # noqa: E731
    px_to_y = lambda p: Y_RANGE[0] + (1 - p / PH) * (Y_RANGE[1] - Y_RANGE[0])  # noqa: E731
    px = {m: (to_u(xs[m]) * PW, y_to_px(score[m])) for m in ms}
    boxes = place(px)

    fig = go.Figure()
    for m in ms:  # leader line from the dot to the nearest point of its label
        x, y = px[m]
        b = boxes[m]
        nx, ny = min(max(x, b[0]), b[2]), min(max(y, b[1]), b[3])
        if math.hypot(nx - x, ny - y) > DOT + 2:
            fig.add_scatter(x=[xs[m], from_u(nx / PW)], y=[score[m], px_to_y(ny)], mode="lines",
                            line=dict(color="#c3c2b7", width=1), hoverinfo="skip")
    fig.add_scatter(x=[xs[m] for m in ms], y=[score[m] for m in ms], mode="markers",
                    marker=dict(size=DOT, color=INK, line=dict(color=SURFACE, width=1.5)), cliponaxis=False,
                    customdata=[short(m) for m in ms],
                    hovertemplate="%{customdata}<br>" + x_title + ": " + x_fmt
                                  + "<br>fully commits %{y:.0f}%<extra></extra>")
    for m in ms:
        b = boxes[m]
        cy = (b[1] + b[3]) / 2
        uri = logo_uri(m)
        if uri:
            fig.add_layout_image(dict(source=uri, xref="paper", yref="paper", x=b[0] / PW, y=1 - cy / PH,
                                      sizex=LOGO / PW, sizey=LOGO / PH, xanchor="left", yanchor="middle",
                                      sizing="contain", layer="above"))
        fig.add_annotation(xref="paper", yref="paper", x=(b[0] + LOGO + GAP) / PW, y=1 - cy / PH,
                           text=short(m), showarrow=False, xanchor="left", yanchor="middle",
                           font=dict(size=11, color=INK_2))
    fig.update_layout(title=dict(text=f"AestheticBench<br><sup style='color:{MUTED}'>{subtitle}</sup>",
                                 x=0, xanchor="left", font=dict(size=20)),
                      font=FONT, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, showlegend=False,
                      width=W, height=H, margin=dict(l=ML, r=MR, t=MT, b=MB))
    fig.update_yaxes(title="Fully commits (%)", range=list(Y_RANGE), ticksuffix="%", gridcolor=GRID,
                     zeroline=False, dtick=10)
    if log_x:
        fig.update_xaxes(type="log", range=[lo, hi], title=x_title, gridcolor=GRID, zeroline=False,
                         tickprefix="$", tickvals=[0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100],
                         ticktext=["0.10", "0.20", "0.50", "1", "2", "5", "10", "20", "50", "100"])
    else:
        fig.update_xaxes(title=x_title, range=[lo, hi], gridcolor=GRID, zeroline=False, tickformat="%b %Y")
    fig.add_annotation(text=foot, xref="paper", yref="paper", x=0, y=-0.12, showarrow=False,
                       xanchor="left", yanchor="top", font=dict(color=MUTED, size=11), align="left")
    return fig
