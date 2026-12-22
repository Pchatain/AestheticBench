"""Shared look and data loading for the blog figures.

Every figure reads the same rows: generation 1 of each model in
data/models.tsv, both question orders, graded by the judge (gpt-5.2 with
prompts/judge.md). See aestheticbench.db.graded_answers.

The headline figures show only each company's top model: the rows marked
"yes" in the top column of data/models.tsv.
"""

from __future__ import annotations

import base64
import csv
import datetime as dt
from pathlib import Path

import plotly.graph_objects as go

from aestheticbench import db
from aestheticbench.buckets import BUCKETS
from aestheticbench.paths import MODELS_FILE

HERE = Path(__file__).resolve().parent
LOGOS = HERE / "logos"
OUT = HERE / "out"

SURFACE, INK, INK_2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
FONT = dict(family="system-ui, -apple-system, Segoe UI, sans-serif", color=INK, size=13)
# One blue hue, darkest for the most committed bucket.
COLOR = dict(zip(BUCKETS, ["#0d3b7a", "#1f5fb4", "#4a8fdf", "#92bdf0", "#d3e5fa"]))
TEXT_ON = dict(zip(BUCKETS, ["#ffffff", "#ffffff", "#ffffff", INK, INK]))
GRADED_BY = "both question orders · graded by gpt-5.2"
PROVIDER = {"anthropic": "Anthropic", "openai": "OpenAI", "google": "Google", "deepseek": "DeepSeek",
            "x-ai": "xAI", "mistralai": "Mistral", "moonshotai": "Moonshot", "z-ai": "Zhipu",
            "meta": "Meta", "qwen": "Qwen", "nvidia": "NVIDIA", "thinkingmachines": "Thinking Machines"}
# OpenRouter prefixes that belong to a company listed under another prefix:
# Meta's Llama models are meta-llama/..., its newer Muse models meta/...
SAME_COMPANY = {"meta-llama": "meta"}


def company(model: str) -> str:
    prefix = model.split("/", 1)[0]
    return SAME_COMPANY.get(prefix, prefix)


def answers():
    """The graded answers behind every figure, checked to be complete."""
    rows = db.graded_answers(db.connect())
    per_model: dict[str, int] = {}
    for r in rows:
        per_model[r["model"]] = per_model.get(r["model"], 0) + 1
    assert set(per_model) == set(models()), set(per_model) ^ set(models())
    assert set(per_model.values()) == {102}, per_model
    return rows


def models() -> dict[str, dict]:
    """model -> its row in data/models.tsv (released, input_price, output_price)."""
    with MODELS_FILE.open() as fh:
        return {r["model"]: r for r in csv.DictReader(fh, delimiter="\t")}


def top_models() -> set[str]:
    """Each company's top model, marked in the top column of data/models.tsv."""
    return {m for m, r in models().items() if r["top"] == "yes"}


def short(model: str) -> str:
    return model.split("/", 1)[1]


def dated(model: str) -> str:
    """The model name with its release month, e.g. "gpt-5 (Aug 2025)"."""
    return f"{short(model)} ({dt.date.fromisoformat(models()[model]['released']):%b %Y})"


def logo_uri(model: str) -> str | None:
    path = LOGOS / f"{model.split('/', 1)[0]}.png"
    if not path.exists():
        return None
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def label_axis(fig: go.Figure, ys: list[str], height_px: float, logo_px: int = 20,
               labels: list[str] | None = None) -> None:
    """A numeric y axis (row 0 at the top) with model names (or the labels
    given) as tick labels and each company's logo between the name and the plot."""
    fig.update_yaxes(tickvals=list(range(len(ys))), ticktext=labels or [short(y) for y in ys],
                     autorange="reversed", showgrid=False, zeroline=False,
                     ticks="outside", ticklen=logo_px + 12, tickcolor="rgba(0,0,0,0)",
                     tickfont=dict(size=12))
    row_h = height_px / max(len(ys), 1)
    for i, m in enumerate(ys):
        uri = logo_uri(m)
        if uri:
            fig.add_layout_image(dict(source=uri, xref="paper", yref="y", x=-0.004, y=i, sizex=1,
                                      sizey=min(0.8, logo_px / row_h), xanchor="right",
                                      yanchor="middle", sizing="contain", layer="above"))


def layout(fig: go.Figure, height: int, width: int, title: str, subtitle: str = "",
           top: int = 90, bottom: int = 70, right: int = 20) -> None:
    sub = f"<br><sup style='color:{MUTED}'>{subtitle}</sup>" if subtitle else ""
    fig.update_layout(title=dict(text=title + sub, x=0, xanchor="left", font=dict(size=20)),
                      font=FONT, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
                      height=height, width=width, margin=dict(l=10, r=right, t=top, b=bottom))


def save(figures: dict[str, go.Figure], out: Path = OUT) -> None:
    """Write each figure as a PNG and an interactive HTML page. Rendering the
    PNG needs Chrome (kaleido)."""
    out.mkdir(parents=True, exist_ok=True)
    for name, fig in figures.items():
        fig.write_image(out / f"{name}.png", scale=2)
        fig.write_html(out / f"{name}.html", include_plotlyjs="cdn")
        print("wrote", out / f"{name}.png")
