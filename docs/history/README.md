# How AestheticBench got here

Specs and the changelog from earlier stages of the project, kept as a record.
They describe code and graders that have since been removed; the tag
`pre-cleanup` marks the last commit with all of it.

- `specs/2026-08-10-q1-split-and-grader-reliability.md`: why the original
  relativism question was split, and grader reliability.
- `specs/2026-08-18-order-bias-and-q2-conditionals.md`: the order-bias
  experiment that led to asking every question in both orders.
- `specs/2026-09-04-confidence-intervals-and-power.md`: the bootstrap error
  bars.
- `specs/2026-11-03-one-generation-per-question.md`: why one generation per
  question order is enough.
- `specs/2026-12-17-combined-grader.md`: how the one-call judge in
  `prompts/judge.md` was tested against the earlier two-call graders and hand
  labels. Its grader id `peters_attempt_at_final_dec13_v2` is now stored as
  `judge_prompt = 'judge'` in the `grades` table.

The database was reorganised on 2026-12-17 by `scripts/migrate_2026_12_cleanup.py`
(see the commit "Migrate the database to responses, grades and hand_labels"):
the old tables are kept in the database as `archive_*`, so ids in the specs
still match. Older experiment logs were never committed; they live in
`results/experiments/` on Peter's machine.
