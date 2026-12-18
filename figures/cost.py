"""Costs: each model's "fully commits" score against its price.

    uv run python figures/cost.py

Prices are OpenRouter list prices in USD per million tokens, from
data/models.tsv (the date each was checked is in its price_checked column).
The blended price weights input and output 3:1. Models no longer listed on
OpenRouter have no price and are left out, with a note on the figure.
"""

import plotly.graph_objects as go
from scatter import FOOT, scatter
from style import answers, models, save, short

from aestheticbench.buckets import question_scores
from aestheticbench.error_bars import scores_with_ci


def figures(rows=None) -> dict[str, go.Figure]:
    score = {m: s for m, (s, _, _) in scores_with_ci(question_scores(rows or answers())).items()}
    info = models()
    priced = {m: (float(r["input_price"]), float(r["output_price"])) for m, r in info.items() if r["input_price"]}
    unpriced = sorted(short(m) for m in info if m not in priced)
    foot = FOOT + "<br>OpenRouter list prices (log scale), checked 2026-12-10 to 2026-12-17." + (
        f" Not shown: {', '.join(unpriced)} (no longer listed on OpenRouter)." if unpriced else "")
    out = {}
    for kind, label, price in [
        ("blended", "Blended price, 3:1 input:output ($ per million tokens)", lambda i, o: (3 * i + o) / 4),
        ("input", "Input price ($ per million tokens)", lambda i, o: i),
        ("output", "Output price ($ per million tokens)", lambda i, o: o),
    ]:
        xs = {m: price(*p) for m, p in priced.items()}
        out[f"cost_{kind}_price"] = scatter(xs, score, True, label, f"Fully commits vs {kind} price",
                                            foot, "$%{x:.2f}")
    return out


if __name__ == "__main__":
    save(figures())
