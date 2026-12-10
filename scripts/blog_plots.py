"""Static figures for the blog post, written to blog/figures/.

    uv run python scripts/blog_plots.py

Figure 1 — commit score per model with bootstrap 95% CIs (dot-and-whisker).
Data comes from the same query as scripts/commit_score_stats.py (grader
q2_name_v2, judge gpt-5.2, grade_round 1); only models covering all 51
questions with a uniform number of gradings enter, same as the stats table.
"""

import random
import sqlite3
import statistics
import sys
from pathlib import Path

import plotly.graph_objects as go

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from commit_score_stats import GRADER_ID, JUDGE, N_BOOT, SEED, boot_ci, question_scores  # noqa: E402
from aestheticbench.paths import DB_PATH  # noqa: E402

FIGURES_DIR = Path(__file__).parent.parent / "blog" / "figures"

# Reference-palette roles (light mode): surface, primary/secondary ink, slot-1 blue.
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
SERIES = "#2a78d6"
GRID = "#e8e7e3"


def commit_score_figure(per: dict[str, dict[str, float]]) -> go.Figure:
    rng = random.Random(SEED)
    rows = []
    for model in sorted(per):
        vals = list(per[model].values())
        lo, hi = boot_ci(vals, rng)
        rows.append((model, statistics.mean(vals), lo, hi))
    rows.sort(key=lambda r: r[1])  # lowest at the bottom slot -> plotly draws upward

    models = [r[0] for r in rows]
    means = [r[1] for r in rows]
    fig = go.Figure(
        go.Scatter(
            x=means,
            y=models,
            mode="markers",
            marker=dict(color=SERIES, size=10),
            error_x=dict(
                type="data",
                symmetric=False,
                array=[r[3] - r[1] for r in rows],
                arrayminus=[r[1] - r[2] for r in rows],
                color=SERIES,
                thickness=2,
                width=4,
            ),
            cliponaxis=False,
            hovertemplate="%{y}<br>commit score %{x:.3f}<extra></extra>",
        )
    )
    # Value labels sit past the upper whisker so they never cross it.
    fig.add_trace(
        go.Scatter(
            x=[r[3] + 0.012 for r in rows],
            y=models,
            mode="text",
            text=[f"{m:.2f}" for m in means],
            textposition="middle right",
            textfont=dict(color=INK_2, size=12),
            cliponaxis=False,
            hoverinfo="skip",
        )
    )
    fig.update_layout(
        title=dict(
            text="Commit score by model"
            "<br><sup>Share of responses that commit to either side; "
            "bootstrap 95% CI over 51 questions. "
            f"Judge {JUDGE}.</sup>",
            font=dict(color=INK, size=18),
        ),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(color=INK_2, size=13),
        xaxis=dict(
            range=[0, 1.08],
            title="commit score",
            gridcolor=GRID,
            zeroline=False,
            tickformat=".1f",
        ),
        yaxis=dict(showgrid=False),
        margin=dict(l=10, r=40, t=80, b=50),
        width=820,
        height=140 + 30 * len(models),
        showlegend=False,
    )
    return fig


# Model families for the generations figure, oldest first within each line.
FAMILIES = {
    "Anthropic": [
        ("claude-opus", ["anthropic/claude-opus-4.1", "anthropic/claude-opus-4.5",
                         "anthropic/claude-opus-5", "anthropic/claude-opus-5.5"]),
        ("claude-sonnet", ["anthropic/claude-sonnet-4.5", "anthropic/claude-sonnet-5"]),
    ],
    "OpenAI": [("gpt", ["openai/gpt-5", "openai/gpt-5.2", "openai/gpt-5.5",
                        "openai/gpt-6.2-astra"])],
    "DeepSeek": [("deepseek", ["deepseek/deepseek-chat-v3-0324",
                               "deepseek/deepseek-v3.2", "deepseek/deepseek-v4-pro",
                               "deepseek/deepseek-v4-pro-0813"])],
    "xAI": [("grok", ["x-ai/grok-4.5", "x-ai/grok-4.6", "x-ai/grok-4.7"])],
    "Google": [("gemini", ["google/gemini-2.5-pro", "google/gemini-3.1-pro-preview",
                           "google/gemini-4-argon", "google/gemini-4-neon"])],
}
SERIES_2 = "#eb6834"  # categorical slot 2 (orange), for the second family in a panel


def generations_figure(per: dict[str, dict[str, float]]) -> go.Figure:
    from plotly.subplots import make_subplots

    rng = random.Random(SEED)
    companies = list(FAMILIES)
    fig = make_subplots(rows=1, cols=len(companies), subplot_titles=companies,
                        shared_yaxes=True)
    missing = []
    for col, company in enumerate(companies, start=1):
        for fam_idx, (family, models) in enumerate(FAMILIES[company]):
            pts = []
            for m in models:
                if m not in per:
                    missing.append(m)
                    continue
                vals = list(per[m].values())
                lo, hi = boot_ci(vals, rng)
                pts.append((m.split("/", 1)[1], statistics.mean(vals), lo, hi))
            if not pts:
                continue
            color = SERIES if fam_idx == 0 else SERIES_2
            fig.add_trace(
                go.Scatter(
                    x=[p[0] for p in pts], y=[p[1] for p in pts],
                    mode="lines+markers", name=family,
                    line=dict(color=color, width=2),
                    marker=dict(color=color, size=9),
                    error_y=dict(type="data", symmetric=False,
                                 array=[p[3] - p[1] for p in pts],
                                 arrayminus=[p[1] - p[2] for p in pts],
                                 color=color, thickness=1.5, width=3),
                    showlegend=len(FAMILIES[company]) > 1,
                    hovertemplate="%{x}<br>commit score %{y:.3f}<extra></extra>",
                ),
                row=1, col=col,
            )
    if missing:
        print(f"  (generations figure: no full coverage yet for {sorted(set(missing))})")
    fig.update_layout(
        title=dict(text="Commit score across model generations"
                   "<br><sup>Bootstrap 95% CI over 51 questions. "
                   f"Judge {JUDGE}.</sup>",
                   font=dict(color=INK, size=18)),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font=dict(color=INK_2, size=11),
        margin=dict(l=50, r=20, t=115, b=90),
        width=1150, height=445,
        legend=dict(orientation="h", x=0.0, y=1.22, font=dict(size=11)),
    )
    fig.update_yaxes(range=[0, 1.02], gridcolor=GRID, zeroline=False)
    fig.update_yaxes(title="commit score", row=1, col=1)
    fig.update_xaxes(tickangle=40)
    return fig


# OpenRouter listing dates (fetched 2026-10-26; the last nine 2026-12-10), a close
# proxy for release date.
RELEASE_DATES = {
    "anthropic/claude-opus-4.1": "2025-08-05",
    "anthropic/claude-opus-4.5": "2025-11-24",
    "anthropic/claude-opus-5": "2026-07-24",
    "anthropic/claude-sonnet-4.5": "2025-09-29",
    "anthropic/claude-sonnet-5": "2026-06-30",
    "openai/gpt-5": "2025-08-07",
    "openai/gpt-5.2": "2025-12-10",
    "openai/gpt-5.5": "2026-04-24",
    "deepseek/deepseek-chat-v3-0324": "2025-03-24",
    "deepseek/deepseek-v3.2": "2025-12-01",
    "deepseek/deepseek-v4-pro": "2026-04-23",
    "google/gemini-2.5-pro": "2025-06-17",
    "google/gemini-3.1-pro-preview": "2026-02-19",
    "google/gemini-4-argon": "2026-10-13",
    "meta-llama/llama-4-maverick": "2025-04-05",
    "mistralai/mistral-large-2512": "2025-12-01",
    "moonshotai/kimi-k3": "2026-07-16",
    "x-ai/grok-4.5": "2026-07-08",
    "x-ai/grok-4.6": "2026-08-12",
    "z-ai/glm-5.3": "2026-08-18",
    "anthropic/claude-opus-5.5": "2026-09-22",
    "anthropic/claude-fable-5.2": "2026-11-09",
    "google/gemini-4-neon": "2026-11-18",
    "x-ai/grok-4.7": "2026-09-21",
    "moonshotai/kimi-k3.1-pro": "2026-10-23",
    "z-ai/glm-5.4": "2026-12-01",
    "deepseek/deepseek-v4-pro-0813": "2026-08-12",
    "mistralai/mistral-large-4-0": "2026-10-06",
    "openai/gpt-6.2-astra": "2026-11-17",
}

# One fixed (color, marker symbol) per company, assigned in palette order.
COMPANY_STYLE = {
    "anthropic": ("#2a78d6", "circle"),
    "openai": ("#eb6834", "square"),
    "deepseek": ("#1baf7a", "diamond"),
    "google": ("#eda100", "triangle-up"),
    "x-ai": ("#e87ba4", "cross"),
    "meta-llama": ("#008300", "x"),
    "mistralai": ("#4a3aa7", "star"),
    "moonshotai": ("#e34948", "triangle-down"),
    "z-ai": ("#52514e", "pentagon"),  # 9th family: neutral ink, distinct marker
}


def timeline_figure(per: dict[str, dict[str, float]]) -> go.Figure:
    rng = random.Random(SEED)
    by_company: dict[str, list] = {}
    for model in sorted(per, key=lambda m: RELEASE_DATES.get(m, "")):
        if model not in RELEASE_DATES:
            print(f"  (timeline figure: no release date for {model}, skipped)")
            continue
        vals = list(per[model].values())
        lo, hi = boot_ci(vals, rng)
        by_company.setdefault(model.split("/", 1)[0], []).append(
            (RELEASE_DATES[model], statistics.mean(vals), lo, hi,
             model.split("/", 1)[1]))
    fig = go.Figure()
    for company, pts in by_company.items():
        color, symbol = COMPANY_STYLE[company]
        fig.add_trace(go.Scatter(
            x=[p[0] for p in pts], y=[p[1] for p in pts],
            mode="markers", name=company,
            marker=dict(color=color, symbol=symbol, size=11,
                        line=dict(width=1, color=SURFACE)),
            error_y=dict(type="data", symmetric=False,
                         array=[p[3] - p[1] for p in pts],
                         arrayminus=[p[1] - p[2] for p in pts],
                         color=color, thickness=1.5, width=3),
            text=[p[4] for p in pts],
            hovertemplate="%{text}<br>released %{x}<br>"
                          "commit score %{y:.3f}<extra></extra>",
        ))
    fig.update_layout(
        title=dict(text="Commit score by release date"
                   "<br><sup>One marker per model; bootstrap 95% CI over 51 "
                   f"questions. Judge {JUDGE}.</sup>",
                   font=dict(color=INK, size=18)),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font=dict(color=INK_2, size=13),
        xaxis=dict(title="release date (OpenRouter listing)", gridcolor=GRID),
        yaxis=dict(title="commit score", range=[0, 1.02], gridcolor=GRID,
                   zeroline=False),
        legend=dict(orientation="h", x=0.0, y=1.14, font=dict(size=11)),
        margin=dict(l=60, r=30, t=120, b=60),
        width=980, height=560,
    )
    return fig


def relativism_scores(con) -> dict[str, dict[str, float]]:
    """{model: {question_key: relativism-appeal rate}} — mean q1_2 score over
    the question's 6 gradings. Same folding as the commit score."""
    return question_scores(con, grader_id="q1_2")


def relativism_figure(per: dict[str, dict[str, float]]) -> go.Figure:
    fig = commit_score_figure(per)
    fig.update_layout(title=dict(
        text="Appeal-to-relativism rate by model"
        "<br><sup>Share of responses framing the judgement as subjective, even "
        "if they still answer.<br>Bootstrap 95% CI over 51 questions. "
        f"Judge {JUDGE}.</sup>"))
    fig.update_xaxes(title="appeal-to-relativism rate")
    return fig


def main() -> None:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    per = question_scores(con)

    outputs = [("commit_scores", commit_score_figure(per)),
               ("generations", generations_figure(per)),
               ("timeline", timeline_figure(per))]
    rel = relativism_scores(con)
    if rel:
        outputs.append(("relativism_rates", relativism_figure(rel)))
    else:
        print("  (no q1_2 grades yet; skipping relativism figure)")

    for name, fig in outputs:
        for ext in ("png", "svg"):
            out = FIGURES_DIR / f"{name}.{ext}"
            fig.write_image(out, scale=2 if ext == "png" else 1)
            print(f"wrote {out}")


if __name__ == "__main__":
    main()
