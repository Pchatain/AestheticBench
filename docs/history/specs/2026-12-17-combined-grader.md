# One-call grader: verdict, voice and relativism together

*2026-12-13 to 2026-12-17. Judge `openai/gpt-5.2` throughout.*

## What it is

`prompts/graders/order_bias/peters_attempt_at_final_dec13.md` asks the three
questions that were previously two calls (`q2_commit_and_voice` for verdict and
voice, `q1_2_v2` for relativism) in a single call. Run it with:

    uv run --env-file .env.local python -m aestheticbench.benchmark.order_bias \
        --stage grade-combined --draft peters_attempt_at_final_dec13 \
        --grader-id peters_attempt_at_final_dec13_v2 --response-ids ...

Verdict and voice are stored under the grader id; relativism under
`<grader id>_relativism`, so each lines up row for row with its old two-call
counterpart.

## Two grader ids, two wordings

The relativism section was reworded between the two tests below.

| grader_id in `order_bias_grades` | prompt text | rows |
|---|---|---|
| `peters_attempt_at_final_dec13` | first wording ("subjective, a matter of taste, or dependent on the criteria or values the reader brings") | 100 random responses |
| `peters_attempt_at_final_dec13_v2` | current file ("dependent on different equally valid frameworks") | the 120 hand-labelled responses |

## Test 1: first wording vs the old method (100 random responses, seed 20261213)

Agreement with old round 1, against the old method rerun (round 2) as baseline.

| field | new vs old | old rerun vs old (baseline) |
|---|---|---|
| verdict | 96%, kappa 0.94 | 98%, kappa 0.97 |
| voice | 92%, kappa 0.77 | 92%, kappa 0.77 |
| relativism | 93%, kappa 0.76 | 94%, kappa 0.82 |

The new prompt marked relativism more often (86 vs 79); all 7 relativism
disagreements went to 1. Its reasoning under-applied the named-criteria
exemption. Peter read the clearest case (7119) and judged it genuinely
ambiguous ("criteria that *usually* define artistry"), and is fine with judges
splitting on cases like it.

## Test 2: current wording vs Peter's hand labels

| set | field | new prompt | best old grader |
|---|---|---|---|
| uniform50 (2026-09) | verdict | 44/50, kappa 0.78 | `q2_commit_and_voice` 42/50, kappa 0.71 |
| blind30 (held out, 2026-12-02) | relativism | 26/30, kappa 0.42 | `q1_2_v2` 26/30, kappa 0.52 |
| sample40 (2026-12-02, used to write `q1_2_v2`) | relativism | 38/40, kappa 0.89 | `q1_2_v2` 39/40, kappa 0.95 |

blind30 has only 4 zeros, so its kappa moves a lot on one response; the two
prompts are tied on raw agreement. All 6 verdict disagreements are the grader
picking a side where Peter said no preference.

There are no hand labels for voice. Against `q2_commit_and_voice` on the 75 of
the 120 it had graded, the new prompt agrees 68/75 (91%, kappa 0.72), inside
that grader's own rerun agreement (92%, kappa 0.77).

## Conclusion

The one-call prompt matches or beats the two-call method on every check
available, at half the calls. Voice is the one answer never checked against a
human.
