# Glossary

Shared vocabulary for AestheticBench. A term is only added here after Peter
confirms it. Once a term is in this file, use it consistently everywhere
(writeups, specs, conversation) and never introduce a synonym for it.

---

**grader** — A model that reads a (question, response) pair and outputs a
score. Graders don't answer benchmark questions; they judge answers written by
other models. The grader the blog uses (called "the judge" in the blog and
the code) has its prompt in `prompts/judge.md`; earlier graders' prompts are in
git history. *Confirmed 2026-09-02; file location updated 2026-12-17.*

**model response** — The text a model writes when asked one of the benchmark's
questions. Model responses are what graders score. Matches the `responses`
table in the database. *Confirmed 2026-09-02.*

**canonical question order** — A benchmark question's wording as originally
written, with the two compared items in their original positions. Stored as
`orientation = 'forward'` in the database. *Confirmed 2026-09-02.*

**reversed canonical question order** — The same question with the two
compared items swapped, so the item originally named first is now named
second. Stored as `orientation = 'reversed'`. *Confirmed 2026-09-02.*

**preference grader consistency %** — The percentage of repeat gradings in
which the preference grader gives the same score to the identical model
response. Measured by grading the same model responses more than once and
counting agreements. Its complement (100% − consistency) is *preference
grader uncertainty* — same measurement, framed as the disagreement rate.
*Confirmed 2026-09-02.*

**commit score** — Per model response: score² under the preference grader, so
1 if the response committed to either side (+1 or −1) and 0 if it expressed no
preference. A model's commit score on a question averages this over the
question's gradings (all generations, both question orders); its overall
commit score averages the question-level scores. *Confirmed 2026-09-05.*

**preference grader** — The grader with id `q2_name_v2`, run by
`openai/gpt-5.2`. Its prompt is built in code by `_name_grader_prompt_v2`
(`src/aestheticbench/benchmark/order_bias.py`), not read from
`prompts/graders/`. The grader names the preferred item (or `no_preference`),
and code maps that name to a score: **+1** = prefers the item named first in
the question, **−1** = prefers the item named second, **0** = doesn't commit
to either. This is the benchmark's headline score. Until the switch to
`q2_name_v2`, the preference grader was `prompts/graders/q2.md`, which asked
the grader for the position (+1/−1) directly. *Confirmed 2026-09-02; updated
to `q2_name_v2` 2026-12-01.*
