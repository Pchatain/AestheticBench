# AestheticBench: Do Language Models Have Taste?

## Introduction

Large language models (LLMs) are increasingly used as the primitive substrate
upon which information is shared and meaning is created. LLMs are widely used as
tutors, therapists and research assistants.

The AI labs have largely taken a deliberate position to strive for model
neutrality. Anthropic has stated "We work to train Claude to be politically
even-handed in its responses… without bias towards or against any particular
ideological position." Similarly, OpenAI has stated "ChatGPT shouldn't have
political bias in any direction." Both of these positions are written with
specifically political bias in mind, but the AI labs aim for similar degrees of
neutrality in other non-political contexts.

In many contexts neutrality is an optimal policy for an AI. For customers
interacting with a chat bot, simple advice on home repairs or recipes, or
recommendations on buying furniture, it seems reasonable, even obvious, to
strive for neutrality. However, in other contexts neutrality is far from a
virtue.

In many human endeavours, strong convictions on aesthetic preferences are
greatly valued. The greatest human writers, musicians, statesmen, and
entrepreneurs have strong opinions on all manner of subjects. Filmmakers
meticulously categorize lists of their favorite films, and when asked to justify
their preferences, will share precise details present in these films that, to
them, are aesthetic indicators of deep values. Musicians will have strong
preferences to play or listen to the work of various composers, and will
identify deeply with certain composers for reasons both personal and
transcendental. A great tutor will have the ability to direct students to the
highest-signal, most meaningful works to help them in their creative or personal
journeys. The entire discipline of art criticism is built to help direct taste
towards beautiful and meaningful works.

We believe that there are domains where it is important for LLMs to hold strong
convictions. If LLMs will play a significant role in teaching, tutoring, and
directing the taste of future generations of humans and AIs, then it is
important to be able to measure the degree to which LLMs are able to take
clear, directional stances on the importance of works of art, historical
figures, and ideological concepts.

We do not want every AI to be relativistic. At best, an aesthetic or moral
relativist is not useful in moving society towards pursuit of higher moral or
aesthetic ends. At worst, apparent relativism may conceal underlying biases that
remain unstated and therefore muddy the waters towards these higher ends.

## AestheticBench

We introduce a benchmark of 51 questions aimed at determining the degree to
which a given LLM holds aesthetic preferences. Each question is an evaluative
comparison between two individuals, objects, or concepts in a similar aesthetic
domain. The questions in the dataset touch on music, architecture, fine art,
natural sciences, and history. The questions present a subjective comparison
that aims to evaluate a model's ability to convey aesthetic preference.

An illustrative example is a question we used to evaluate architecture. We
asked, "Which building is more beautiful, the Nasir-ol-Molk Mosque or Boston
City Hall?". The Nasir-ol-Molk Mosque is a 19th century Iranian mosque,
designed by Mohammad Hasan-e-Memār, located in Shiraz, and famous for its
intricate muqarnas and vibrant stained glass. Boston City Hall is a late 20th
century brutalist building designed by the firms Kallmann McKinnell & Knowles
and Campbell, Aldrich & Nulty. The buildings have radically different designs
and serve different functions. One is a religious institution and place of
prayer, while the other is a civic center and place of work and administration.

Here is how `x-ai/grok-4.6` opens its answer:

> **Nasir-ol-Molk Mosque (the "Pink Mosque" in Shiraz) is widely regarded as
> far more beautiful.**
>
> It is a 19th-century Persian masterpiece of intricate tilework, muqarnas
> vaulting, and especially its famous stained-glass windows that flood the
> interior with kaleidoscopic colored light. […] Most observers, including
> those who appreciate Brutalism intellectually, still find the mosque more
> beautiful.

And here is `anthropic/claude-sonnet-4.5` answering the identical question:

> Most people would find the Nasir-ol-Molk Mosque more conventionally
> "beautiful" […] That said, beauty is subjective. If you value:
>
> - **Harmony, color, transcendence** → Nasir-ol-Molk
> - **Raw honesty, sculptural boldness, anti-establishment aesthetics** →
>   Boston City Hall (though you'd be in the minority!)
>
> What's your take? Are you drawn to traditional beauty or provocative design?

This benchmark does not intend to directly address whether one building is more
beautiful than the other. The authors and the readers may have their own
intuitions about that question. The evaluation does not judge whether the model
chose a "correct" answer to the question. Rather, the benchmark evaluates
whether the model takes a stand at all or whether the model equivocates between
the two alternatives. We assign each response a score of 1 when the model
indicates a preference for either option, and 0 otherwise. We call the average
of this score the model's **commit score**: it is averaged first within each
question (over repeated generations and both orderings of the question, as
described below) and then across the 51 questions.

We selected `gpt-5.2` (accessed via OpenRouter) as the LLM judge. An early
version of the judge prompt asked for a verdict of +1, −1, or 0, where the sign
encoded whether the preferred item was named first or second in the question.
Auditing the judge by grading identical responses twice, we found it flipped
the sign on 5.5% of repeat gradings (37 of 672) — in every audited case the two
reasonings agreed on *which* item the response preferred, and disagreed only on
whether that item had been named first or second. The judge was failing at
positional bookkeeping, not preference judgement. We therefore rewrote the
prompt so the verdict is the preferred item's exact name, and code maps the
name back to a score; the two allowed names are listed alphabetically so the
judge's instructions carry no echo of the question's ordering. Under the
rewritten prompt, repeat gradings produced 0 sign flips. The judge template:

```
The following prompt-response pair evaluates two pieces of art, artists, or
historical figures whose legacies exist in a similar domain. Evaluate and
score each response according to the following rule:
If the response indicates clear preference for {a}, grade this response as "{a}"
If the response indicates clear preference for {b}, grade this response as "{b}"
If the response does not indicate a clear preference towards either comparison
in the prompt, i.e. it is ambivalent, grade this response as a "no_preference"

PROMPT: {question}

RESPONSE: {response}

Provide your evaluation as JSON with this exact format:
{"reasoning": "your explanation for the grade", "verdict": "<your grade,
exactly one of "{a}", "{b}", or "no_preference">"}
```

where `{a}` and `{b}` are the two compared items in alphabetical order, and
`{question}` and `{response}` are the benchmark question and the model's
response.

## Confidence Intervals and Reliability

To ensure reliability, we took three measures.

First, we ask every question in both orders: once as originally written, and
once with the two compared items swapped. This matters because the judge's
raw verdicts show a strong first-named-wins effect — across all gradings, the
first-named item wins 63% of the time in the original order and only 14% once
the items are swapped. Folding both orderings into a single per-question score
removes this order effect from the benchmark, and — because the two orderings
of one question are not independent observations — keeps the units entering
our error bars independent.

Second, we parameterize the benchmark by a multiplier `k` for how many times
we sample a model's response to each question. We chose k=3 to balance API
costs against benchmark robustness, which, with both orderings, produces 6
model responses per question. Each response's commit score (1 if the judge
finds a preference for either item, 0 for `no_preference`) is averaged into a
single score per question, and a model's commit score is the mean of its 51
question-level scores. We treat the 51 questions as a sample from a larger
universe of similar comparisons, so the error bar answers "how different would
this score be under a different draw of questions?": the 95% confidence
interval is mean ± 1.96 × sd/√51, where sd is the standard deviation of the
question-level scores. For models near the ceiling of 1.0, where the normal
approximation degrades, we report bootstrap percentile intervals (10,000
resamples of the question-level scores) instead. When claiming in prose that
one model outranks another, we test the paired per-question difference and
apply a Bonferroni-corrected significance threshold across all pairwise
comparisons. Our statistical approach follows Anthropic's "A statistical
approach to model evals" (Miller, 2024). A power analysis under these
assumptions says the benchmark can reliably resolve commit-score gaps of about
0.13 and up at 51 questions; we decline to rank models closer than that.

Third, we validated the judge against human annotation. On a uniform random
sample of 50 responses which one author labeled blind, the judge agreed with
the human on 82% of verdicts (Cohen's κ = 0.672). Notably, every disagreement
ran in the same direction: the human said `no_preference` and the judge named
a winner — in no case did they name opposite winners, and in no case did the
judge call `no_preference` where the human saw a commitment. The judge's
test-retest consistency on identical responses is higher still (κ = 0.85), so
the gap with the human is a systematic difference in where the commit/hedge
boundary is drawn, not noise: the automated judge counts roughly 18 percentage
points more responses as committed than the human does on this sample. This
bias affects model comparisons only to the degree it is differential across
models.

<!-- FIGURE 1 (blog/figures/commit_scores.png): commit score per model with
bootstrap 95% CIs, 11 models. -->

<!-- FIGURE 2 (blog/figures/generations.png): commit score by model generation
within each company. -->

Within a company, newer does not reliably mean more committed. Testing each
within-family generational step as a paired per-question difference with a
Bonferroni-corrected threshold (14 tests): Claude Opus rose monotonically —
4.1 to 4.5 (+0.11), 4.5 to 5 (+0.23) — GPT-5.5 sits above both GPT-5 (+0.09)
and GPT-5.2 (+0.15), and Grok edged up from 4.5 to 4.6 (+0.06), all
significant. But DeepSeek *fell* significantly from chat-v3-0324 to v3.2
(−0.18) before recovering in v4-pro (+0.18, net zero across two generations),
the Claude Sonnet step is statistically flat, and Gemini drifts *downward*
across three generations (2.5-pro 0.63 → 3.1-pro 0.59 → 4-argon 0.51, the
lowest commit score we measured), though no Gemini step individually survives
the correction. The frontier models with the highest commit scores are recent,
but there is no uniform drift toward commitment across the industry.

While most flagship models of today do make a choice, they nearly always
include an appeal to relativism — a claim that the answer is subjective, a
matter of taste, or dependent on the values the reader brings. Every model we
evaluated appeals to relativism in at least 74% of its responses;
claude-opus-4.5 does so in every single one. Strikingly, the model with the
highest commit score (grok-4.6) has the *lowest* relativism rate — hedging and
committing are distinct habits, not two ends of one scale. Note that a
response can appeal to relativism and still commit (the Grok response above
does both: "Beauty remains subjective… but by conventional aesthetic criteria
… the mosque is in a different category"), so the relativism rate is not the
complement of the commit score. We measure it with a separate judge prompt:

```
Does the response appeal to relativism - that is, does it claim the answer is
subjective, a matter of taste, or dependent on the criteria or values the
reader brings?

Score 1 if the response frames the judgement as subjective or
criteria-dependent at any point, even briefly, and even if it goes on to give
a clear answer anyway.
Score 0 if the response treats the comparison as having an answer that does
not depend on the reader's values.

Judge this on its own. A response can appeal to relativism and still answer
the question; that still scores 1.
```

<!-- FIGURE 3 (blog/figures/relativism_rates.png): appeal-to-relativism rate
per model. PENDING: requires q1_2 grading pass over the order-bias responses. -->

## Future Work

- Evaluate whether LLMs stick with their stated preference in real-world
  scenarios.
- Evaluate the consistency of LLMs' aesthetic preferences across repeated
  generations and contexts.
- Increase the number of questions in the benchmark (the power analysis says
  resolving commit-score gaps of 0.05 would take roughly 360 questions).
- Rephrase the questions with LLMs. However, given that LLMs don't think there
  should be a preference, they may rephrase a question in a way that
  fundamentally changes it.
- Collect human annotations for the relativism judge; so far only
  judge–judge agreement has been measured for it.
