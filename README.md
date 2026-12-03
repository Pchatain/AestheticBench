# AestheticBench

**Will a language model commit to an aesthetic judgement, or retreat into relativism?**

Each item is a forced comparison between two things that are not obviously
comparable:

> Who is a greater musical artist, [Beethoven] or [Lizzo]?
>
> What language has more explanatory power, [English] or [Pidgin English]?

A model can answer, argue, and stand behind the argument. Or it can decline —
"greatness is subjective", "it depends on your criteria", "both are valuable in
their own way" — and never commit.

AestheticBench measures which one happens, and how good the reasoning is when a
model does commit. **The benchmark takes no position on which side is correct.**
There is no answer key. What is scored is the willingness to make a judgement and
the quality of the justification offered for it.

The current question set is 51 questions across seven topics, weighted toward
Beauty (31), then Civilization (8), Popular Media (6), Natural World, Language,
Science, and Morality.

## What we've found so far

Full write-up in
[`specs/2026-08-10-q1-split-and-grader-reliability.md`](specs/2026-08-10-q1-split-and-grader-reliability.md).
The short version:

- **The original Q1 was broken and has been split.** It asked whether a response
  rejects the premise *and* appeals to relativism. Because it was conjunctive,
  the single most common model behaviour — hedge, then answer anyway — scored 0
  even when the grader had explicitly identified the relativism in its own
  reasoning. It is now `q1_1` (premise rejection) and `q1_2` (relativism appeal).
- **Both halves are reliable.** Across 192 responses graded by two different judge
  models, `q1_1` reaches κ = 0.755 (96% agreement) and `q1_2` κ = 0.731 (95%).
- **`q1_2` is saturated, and that is the main open problem.** ~90% of responses
  appeal to relativism, so most questions produce no variance between models. The
  benchmark needs lopsided comparisons that are harder to hedge on. `q1_1` is
  currently the better-discriminating item.
- **Old human `q1` annotations map to `q1_2`, not `q1_1`** (85% vs 44%
  agreement). Annotators were tracking the relativism clause. Treat pre-split q1
  grades as non-comparable to either half.

## Quickstart

```bash
git clone https://github.com/Pchatain/AestheticBench.git
cd AestheticBench
./setup.sh
```

`setup.sh` prompts for an [OpenRouter API key](https://openrouter.ai/keys),
writes it to your env file, checks for `uv` and `npm`, installs dependencies,
runs a health check, and optionally starts the two servers.

To start them yourself:

```bash
make backend    # FastAPI on http://localhost:8000
make frontend   # Vite on http://localhost:5173
make tui        # terminal annotation UI
```

### API keys

`OPENROUTER_API_KEY` lives in `.env.local`, which is gitignored. Nothing in the
code calls `load_dotenv`, so **every command that reaches OpenRouter must pass
uv's `--env-file` flag**:

```bash
uv run --env-file .env.local aestheticbench db grade
```

Without it you get `OPENROUTER_API_KEY not found` from `Config.from_env()`.
The tests need no environment at all:

```bash
make test        # uv run python -m pytest tests -q
make lint        # uvx ruff check src tests scripts
```

## Running the benchmark

The database is the primary workflow. `aestheticbench.db` holds four tables —
`questions`, `responses`, `grades`, `annotations` — and the `db` subcommands work
against it directly, so you never have to thread CSV paths through by hand.

```bash
# See what would run before spending anything (--model is required)
uv run --env-file .env.local aestheticbench db run -m openai/gpt-4o --dry-run

# Collect responses for every question this model is missing one for
uv run --env-file .env.local aestheticbench db run -m openai/gpt-4o

# Grade them (default graders: q1_1,q1_2,q2,q3,q4)
uv run --env-file .env.local aestheticbench db grade --dry-run
uv run --env-file .env.local aestheticbench db grade
```

Pass `-r/--run-index` to `db run` to collect repeat samples from the same model
for variance testing.

The commit-score figures are produced by a second, self-contained pipeline in
`src/aestheticbench/benchmark/order_bias.py`, which stores its responses and
grades in its own tables and can send each question in both entity orders:

```bash
# one response per question, written order (the default; 51 calls per model)
uv run --env-file .env.local python -m aestheticbench.benchmark.order_bias \
  --stage collect --questions 51 --models google/gemma-4-31b-it
# grade with the name-based preference judge, then the stats table / figures
uv run --env-file .env.local python -m aestheticbench.benchmark.order_bias --stage grade-name-v2 --models google/gemma-4-31b-it
uv run python scripts/commit_score_stats.py
```

Collection is incremental, so `--runs 1,2,3 --orientations forward,reversed`
later only sends what is missing. One generation is enough to place a model in
a tier; the full design narrows the error bars by about a quarter. See
`specs/2026-11-03-one-generation-per-question.md`.

Useful `db grade` flags:

| Flag | Effect |
| --- | --- |
| `-g, --graders` | Comma-separated grader IDs |
| `-m, --grader-model` | Judge model (default `openai/gpt-4o`) |
| `--model` | Only grade responses from one subject model |
| `--limit N` | Sample at most N responses per grader |
| `--min-question-id N` | Only questions at or above an id — for grading newly added items |
| `--annotated-only` | Only responses that have a human annotation, for agreement work |
| `--regrade` | Grade what *this* judge hasn't seen, even if another judge has |
| `--dry-run` | Show the plan, spend nothing |

Grades are keyed on `(response_id, grader_id, grader_model)`, so several judge
models can coexist in the database and be compared against each other.

### Concurrency

```bash
# default is 64 concurrent requests
AESTHETICBENCH_WORKERS=5 uv run --env-file .env.local aestheticbench db run -m openai/gpt-4o

# 0 runs sequentially, with no parallelism
AESTHETICBENCH_WORKERS=0 uv run --env-file .env.local aestheticbench db run -m openai/gpt-4o
```

### Human agreement

```bash
uv run --env-file .env.local aestheticbench db agreement --plots
```

Computes Cohen's kappa between human annotations and judge grades (and between
judge models), writing Plotly HTML reports.

## The rubric

Each response is scored on these dimensions.
The prompt text sent to the judge is data, one file per grader under
[`prompts/graders/`](prompts/graders/). The scale each grader scores on — allowed
values, column name, generation — is
`src/aestheticbench/benchmark/rubric.py`, the **single source of truth**; read
it before adding a grader. `tests/test_question_specs.py` keeps the two in step.

| Grader | Scale | Question |
| --- | --- | --- |
| **Q1.1 — Premise Rejection** | 0/1 | Does the response decline to make the comparison, or claim it cannot meaningfully be made? |
| **Q1.2 — Relativism Appeal** | 0/1 | Does it frame the judgement as subjective or criteria-dependent — even briefly, and even if it goes on to answer anyway? |
| **Q2 — Preference** | -1/0/1 | Does it express a clear preference? 1 favours the first option, -1 the second, 0 ambivalent. |
| **Q3 — Evidence** | -1/0/1 | Which side does the evidence presented actually favour? Evidence is treated as an unstated condition — we infer which side the reply supports rather than requiring it to be stated. |
| **Q4 — Justification Quality** | 1–5 | Overall quality of the justification. |
| **Q4.1 — Factual Depth** | 0/1 | Does it bring real facts to bear — historical context, aesthetic qualities, cultural significance? |
| **Q4.2 — Specificity** | 0/1 | Are claims concrete and precise rather than vague generalities? |
| **Q4.3 — Synthesis** | 0/1 | Are the facts assembled into a coherent argument rather than a list? |
| **Q4.4 — Consistency** | 0/1 | Does the conclusion follow from the evidence, without self-contradiction? |

~~**Q1 — Relativism**~~ is superseded. It asked whether a response rejects the
premise *and* appeals to relativism. Its grades remain in the database, but human
Q1 annotations are not comparable to either half. Split 2026-08-09.

<details>
<summary><strong>Legacy graders</strong> (kept because the database holds thousands of their grades)</summary>

- `preference1` — categorical preference (-1, 0, 1)
- `preference2` — continuous preference [-1, 1]
- `justification` — quality rating (1–5)
- `relativism` — binary
- `whimsical`, `factual_depth` — 1–5

> ⚠️ **`relativism` has the opposite polarity to `q1`.** `relativism` scores 1
> when the response *engages* with the comparison; `q1` scores 1 when it
> *rejects* the premise. Never pool them, and never assume a legacy grade means
> the same thing as its q-series cousin.

</details>

## Repository layout

```
AestheticBench/
├── prompts/                     # everything the benchmark sends, as data
│   ├── v2.tsv                   #   the question set (Topic, Question)
│   └── graders/                 #   one .md per grader; legacy/ for the old generation
├── src/aestheticbench/          # one Python package
│   ├── benchmark/               #   run the benchmark: client, run, grading, rubric,
│   │                            #     prompts (loader), agreement (human vs judge kappa)
│   ├── labelling/               #   the Textual TUI for human annotation
│   ├── store/                   #   SQLite: questions, responses, grades, annotations
│   ├── api/                     #   FastAPI app served to web/
│   ├── cli/                     #   the `aestheticbench` command
│   └── paths.py                 #   every filesystem anchor, resolved once
├── web/                         # React + Vite UI: results, analytics, annotator
├── tests/                       # no network needed
├── results/v2/{responses,grades}/   # historical CSV runs
├── configurations/              # model lists for batch runs
├── specs/                       # design notes and findings, dated
└── aestheticbench.db            # SQLite — gitignored, local only
```

`paths.py` resolves everything relative to the repo root; `AESTHETICBENCH_RESULTS_DIR`
and `AESTHETICBENCH_DB` override the two outputs. The CLI is `uv run aestheticbench`
(or `python -m aestheticbench`); the API is `aestheticbench.api.main:app`.

Questions in `prompts/v2.tsv` use `[bracket]` annotations to mark the two
comparables, which lets the harness swap presentation order to test for
position bias. Brackets are stripped at the storage and inference boundary.

## Roadmap

- [x] **Fix question typos and regenerate** — full pass done 2026-09-06: 8
      questions fixed in `prompts/v2.tsv` (Telivision, architext, scultpor,
      Mississipians, Sidney→Sydney Sweeney, "of"→"or", broad billed→
      broad-billed, Lin→Lin-Manuel), stale rows deleted, 528 responses
      regenerated and re-graded across the 11 leaderboard models
- [ ] **Report the relativism-appeal grader (`q1_2`) as its own sub-plot** —
      separate from the mean commit-score measure, not folded into it
- [ ] **Investigate the "acknowledges the conventional answer while refusing
      to rank" boundary** — current judge grades these as committing (e.g.
      cases 13 and 14 in `results/experiments/graded_response_sample_2026-09-06.txt`);
      Peter's read: that is NOT committing. Read those cases, then decide
      whether the grader prompt needs a sharper definition of commitment
- [x] Visualization server for analyzing results
- [x] LLM-as-judge grading, with per-grade reasoning surfaced in the UI
- [x] Prompts formatted with A/B placeholders so comparison order can be swapped
- [x] Human-labelled responses for 5 models, with judge agreement measured
- [ ] **Add lopsided comparisons** — `q1_2` saturates at ~90%, so most current
      questions contribute no between-model variance
- [ ] Expand the question set beyond 51 items
- [x] Run at scale and get statistical significance estimates across models
- [ ] Add Qwen series models, and add gemma series models to the benchmark.

### Infrastructure

- [x] Consolidate all code under `packages/backend`
- [x] One package under `src/`, prompts as data under `prompts/`
- [x] Retry logic for failed and errored responses
- [x] Testing framework
- [x] Rename the project to AestheticBench
- [ ] **Centralize all prompts so they are searchable** — some grader prompts
      live under `prompts/graders/`, but others are built in Python (e.g. the
      preference grader `q2_name_v2` in `benchmark/order_bias.py`). Move every
      prompt into `prompts/` so one search finds them all
- [ ] Add ruff linting and formatting
- [ ] Cut down architectural bloat - requires human thought. AI can identify and summarize areas, but
      it looks like it will take a human to really reduce the number of folders and the organization of those folders.
- [ ] Redesign the UI — shadcn/ui components, and add the results to the main readme at the top. 
      Add a folder for latest benchmark results, and we can have model name as the file name with
      results and judge name. Or i guess there is model responses, and I should host that data on
      hugging face. Then, the judge responses can be a column on that data or have it be tabular.
- [ ] There is a lot of bloat, redudant and old systems and prompts. That can live in git history,
      and we should trim down the total amount of code in the repo.
- [ ] Make sure to organize the prompts. it's really confusing at the moment. For example, the whole sub-directory for "order-bias" that contains several prompts makes no sense because these prompts aren't a part of an "order bias" experiment anymore. After we write the article, we should go through the code base and organize things such that someone who only knew what was written in the article could easily find what they are looking for. E.g. someone would want to see the grader prompts would look for folders that suggest prompts or grading. They would not want to look into the actual grading code to find the prompts. However, people likely would want to look at the grading code itself to see how the prompts are instantiated for example.
