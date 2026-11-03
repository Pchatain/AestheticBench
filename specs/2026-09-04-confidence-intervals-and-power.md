# Confidence intervals and power for the commit score

*2026-09-04. Numbers reproduced by `scripts/commit_score_stats.py`. Method
follows Anthropic's "A statistical approach to model evals". Terms as in
`GLOSSARY.md`.*

## The score

Per model response, **commit = score²** under the preference grader: 1 if the
response committed to either side (+1 or −1), 0 if `no_preference`. A model's
**commit score on a question** is the mean of commit over its 6 gradings there
(3 generations × 2 question orders). A model's **commit score** is the mean of
its 51 question-level scores.

Folding both question orders into the question-level score does two jobs at
once: it removes the measured first-named-wins order effect from the score,
and it keeps the units entering the standard error independent (the two
orders of one question are not independent, so they must never be counted as
separate observations — that is the post's "cluster on the unit of
randomization" warning applied here).

## Error bars

Framing: the 51 questions are treated as a sample from a larger universe of
similar questions. The error bar answers "how different would this score be
under a different draw of questions?" — so **n is the number of questions**,
and nothing else in the pipeline (generations, gradings) can substitute for
more questions.

SEM = sd(51 question scores) / √51, and the 95% interval is mean ± 1.96·SEM.

Judge `openai/gpt-5.2`, grader `q2_name`, grade round 1:

| model | commit score | SEM | normal 95% CI | bootstrap 95% CI |
| --- | --- | --- | --- | --- |
| claude-sonnet-4.5 | 0.742 | 0.053 | [0.637, 0.847] | [0.637, 0.843] |
| grok-4.6 | 0.961 | 0.023 | [0.916, 1.000]* | [0.908, 0.997] |

### The boundary caveat (*)

The commit score cannot exceed 1, but the ±1.96·SEM interval is symmetric and
for grok-4.6 its raw upper limit is 1.005 — an impossible value. Near a
boundary the sampling distribution of the mean is skewed and the normal
approximation degrades. The table clips at 1.0 and marks the row; the
**bootstrap percentile interval** (10,000 resamples of the 51 question scores,
seed 20260904) is the principled alternative and never leaves the possible
range. The two agree to ~0.01 away from the boundary, so this is a reporting
detail, not a different conclusion — but for models near ceiling, quote the
bootstrap interval.

## Comparing models: paired differences

Every model answers the same 51 questions, so comparisons use the per-question
difference, which cancels shared question difficulty:

    sonnet-4.5 − grok-4.6: −0.219, sd_d = 0.339, SEM 0.047,
    bootstrap 95% CI [−0.314, −0.134] — excludes zero.

### Multiple comparisons

With m models there are m(m−1)/2 pairwise tests; at 95% confidence, roughly 5%
of true-zero differences will falsely show as significant (5 models → 10 tests
→ ~0.5 expected false positives). Policy for the blog post: report every CI,
apply a Bonferroni-corrected threshold (α/№ tests) before *claiming* any
pairwise ordering in prose, and say that's what was done. Bonferroni is
conservative; that is the right direction for a v1 with few tests.

## Power analysis

Question answered: "what is the smallest true commit-score difference δ this
benchmark could reliably detect?" — and its inverse, "how many questions would
detecting δ take?" For a paired two-sided test at significance α and a target
detection probability ("power"):

    n = (z_{1−α/2} + z_{power})² · sd_d² / δ²
    MDE at fixed n = (z_{1−α/2} + z_{power}) · sd_d / √n

with z_{0.975} = 1.96 and z = 0.84 (80% power) or 1.28 (90%).

**What it depends on — the assumptions:**

1. **sd_d = 0.339**, the per-question sd of the paired difference, taken from
   the one pilot pair (sonnet−grok). This is the load-bearing input and it is
   pair-specific: two models that hedge on the *same* questions have small
   sd_d (differences cancel per-question) and are cheap to separate; models
   with disjoint hedging patterns are expensive. Re-estimate it as more model
   pairs land.
2. Questions are independent draws from the population of interest (the same
   framing as the error bars; the orientation-folding preserves it).
3. The mean difference is approximately normal (CLT over n questions).
4. sd_d already includes generation and grader noise at k=3 — raising k would
   shrink it somewhat, but the question-level component dominates (hedging is
   mostly a property of the question), so **more questions, not more samples,
   is the lever**.

**Results** (α = 0.05):

| | MDE at n=51 | n for δ=0.05 | δ=0.10 | δ=0.15 | δ=0.20 |
| --- | --- | --- | --- | --- | --- |
| 80% power | 0.133 | 362 | 91 | 41 | 23 |
| 90% power | 0.154 | 484 | 121 | 54 | 31 |

So: **detecting δ ≈ 0.05 is out of reach at 51 questions — it needs ~360.**
At the current size the benchmark can distinguish commit-score gaps of ~0.13
and up. Observed pilot gap: 0.22 (detectable, and detected). Whether δ=0.05
even matters is a judgment call: on a 0–1 scale where observed models sit at
0.74 and 0.96, a 5-point gap is small; the honest v1 posture is to report the
MDE and decline to rank models closer than it.

## Grader error and what the intervals do/don't contain

- **Random grader error is already inside the error bars.** Question scores
  are computed through the grader, so its test-retest noise (~4% of readings
  flip, all on the commit/hedge boundary; measured 2026-09-02) is part of the
  spread the SEM measures. Its share is small: ~±0.01 of the ~0.05 SEM.
- **Symmetric-drift bound:** across 960 repeat gradings the flips were 22
  toward commit vs 18 toward hedge — net ~0.4%, negligible against the SEM.
- **Judge choice is the real systematic term.** gpt-5.2 and sonnet-4.5 agree
  on 90% of gradings under `q2_name`; a different judge could shift all
  models' scores by a few points in a correlated way. This sits *outside* the
  error bars (epistemic, in the blog's taxonomy). Mitigation: the grader
  rewrite removed the largest known systematic error (53 → 0 sign flips;
  orientation consistency gap closed — see the 2026-08-18 spec's grader
  section and the 2026-09-02 sign-flip audit). Residual check available at
  any time: recompute the table under the sonnet judge (grades exist for the
  20-question subset; ~$3 to extend).

## Reproducing

    uv run python scripts/commit_score_stats.py

Models enter the table only with full coverage (51 questions × 2 orders × 3
generations under `q2_name`/gpt-5.2). Currently: claude-sonnet-4.5, grok-4.6.
Adding a model = one `--stage collect` + one `--stage grade-name` run
(~490 calls, ~$4–5), then rerun the script.
