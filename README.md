# AestheticBench

Each of the 51 questions asks a model to compare two things in the same domain:

> Which building is more beautiful, the Nasir-ol-Molk Mosque or Boston City Hall?

The benchmark doesn't judge which answer is right. It measures whether the
model picks a side, says so in its own voice, and doesn't fall back on "it's
subjective". A model's score is the share of its answers that do all three
("fully commits").

## Leaderboard

![AestheticBench leaderboard: each company's top model's fully-commits score with a 95% confidence interval](figures/out/leaderboard.png)

Each company's top model (the `top` column of [`data/models.tsv`](data/models.tsv)).
Error bars are 95% percentile-bootstrap intervals over the 51 questions; every
model, and each company's models over time, are in [`figures/out/`](figures/out).
Blog post: *coming soon* (TODO: link).

## Reading the blog post? Start here

| Blog section | What it describes | Where it is |
|---|---|---|
| AestheticBench | the 51 questions | [`data/questions.tsv`](data/questions.tsv) |
| | asking each model each question in both orders | [`src/aestheticbench/ask.py`](src/aestheticbench/ask.py) |
| | the models, release dates, prices, and each company's top model (`top` column) | [`data/models.tsv`](data/models.tsv) |
| Results | the judge's prompt, word for word | [`prompts/judge.md`](prompts/judge.md) |
| | how the prompt is filled in and the judge's answer read | [`src/aestheticbench/judge.py`](src/aestheticbench/judge.py) |
| | the five buckets and the "fully commits" score | [`src/aestheticbench/buckets.py`](src/aestheticbench/buckets.py) |
| | the score and percent breakdown figures (top models, all models, one per company) | [`figures/fully_commits.py`](figures/fully_commits.py), [`figures/results_breakdown.py`](figures/results_breakdown.py) |
| What do they prefer? | the per-question figure | [`figures/specific_preferences.py`](figures/specific_preferences.py) |
| Appendix: confidence intervals | bootstrap error bars over questions | [`src/aestheticbench/error_bars.py`](src/aestheticbench/error_bars.py) |
| Appendix: agreement with our labels | kappa between the judge and hand labels | [`src/aestheticbench/agreement.py`](src/aestheticbench/agreement.py) |
| | the apps we label with | [`src/aestheticbench/annotate/`](src/aestheticbench/annotate), [`web/`](web) |
| Costs | score against price | [`figures/cost.py`](figures/cost.py) |
| Scaling trends | score against release date, per company | [`figures/scaling_trends.py`](figures/scaling_trends.py) |

## Exactly what is sent

- **To the model:** the question with its two items in the written order
  ("forward") or swapped ("reversed"), brackets removed, as a single user
  message. No system prompt; temperature and other settings are the
  provider's defaults. See the top of `ask.py`. The one exception is a
  generous `max_tokens` cap, there only to keep OpenRouter's up-front cost
  reservation small; a reply the cap cuts off is never stored, so every stored
  reply is one the model finished. See the top of `openrouter.py`.
- **To the judge (gpt-5.2):** `prompts/judge.md` with `{question}` (the exact
  prompt the model got), `{response}`, and `{a}`/`{b}`, the two items **in
  alphabetical order**, so the judge's options don't reveal which item the
  model read first. See the top of `judge.py`.
- To see both for real without sending anything:
  `uv run aestheticbench ask --dry-run` and
  `uv run aestheticbench judge --dry-run --runs 2`.

## Running it

```bash
./setup.sh                       # saves your OpenRouter key to .env.local, installs, runs the tests
```

Commands that call OpenRouter need the key loaded with `--env-file`:

```bash
uv run --env-file .env.local aestheticbench ask      # collect missing replies (asks before sending)
uv run --env-file .env.local aestheticbench judge    # grade ungraded replies (asks before sending)
uv run aestheticbench scores                         # each model's score, error bar and buckets
uv run aestheticbench agreement                      # judge vs hand labels
make figures                                         # every blog figure, into figures/out/
make tui                                             # label responses in the terminal
make backend & make frontend                         # label responses in the browser (localhost:5173)
make test
```

Both `ask` and `judge` only send what isn't already in the database, so a run
that stops partway can be restarted with the same command. Each prints a
progress line with an ETA every 30 seconds.

## The database

`aestheticbench.db` (SQLite, not in git) has three tables:

- `responses`: one row per model, question, question order and generation,
  with the exact prompt sent and the reply.
- `grades`: the judge's verdict (the preferred item's name, or
  `no_preference`), voice, relativism and reasoning for a response.
- `hand_labels`: our labels for the same three answers.

Tables named `archive_*` hold earlier experiments and grader versions; nothing
in the code reads them. The blog uses generation 1 (`run_index = 1`); some
models also have generations 2 and 3.

## History

How the benchmark got here (the order-bias experiment, earlier graders, how
the judge prompt was chosen) is in [`docs/history/`](docs/history). The code
for those experiments is in git history; the tag `pre-cleanup` marks the last
commit before this layout.

## TODO

- [ ] Link the blog post here and in the Leaderboard section once it's published: `BLOG_POST_URL`
- [ ] Publish the data with [Datasette](https://datasette.io/), so the responses,
      grades and hand labels can be browsed and queried without cloning the repo
- [ ] Set up a GitHub Actions workflow that runs the benchmark on new models,
      updates the data, and publishes new plots
