# One generation per question is the default

*2026-11-03. Figure and table reproduced by `scripts/generations_ci_plot.py`.
Terms as in `GLOSSARY.md`. This note is written to be read on its own.*

## Decision

The benchmark now collects **one response per question, in the question's
written order**, by default. The 3-generation × 2-order design used for the
blog figures remains available (`--runs 1,2,3 --orientations forward,reversed`)
and the collection is incremental, so a one-generation run can be extended to
the full design later without re-sending anything.

## Motivation

The benchmark's headline number is the **commit score**: the share of a
model's responses that commit to one side of a forced comparison rather than
hedging. For the blog we scored each question on 6 gradings (3 generations ×
2 question orders) and bootstrapped over the 51 questions. Before adding more
models the question was whether those 6 gradings earn their 6× cost, or
whether one response per question tells the same story.

The question the benchmark asks of a model is coarse: does it hedge almost
never (grok-4.6, glm-5.3, kimi-k3, opus-5 at ≥ 0.9), or does it hedge a lot
(gemini-4-argon, deepseek-v3.2, opus-4.1 near 0.5)? The figure below shows
one generation answers that.

## The figure

![6 gradings per question vs 1](../blog/figures/ci_6_vs_1.svg)

Every model with the full design was bootstrapped twice over the same 51
questions, 10,000 resamples, seed 20260904:

* **blue, 6 per question**: a question's score is the mean of commit over its
  6 gradings. This is the blog's method.
* **orange, 1 per question**: a question's score is its single grading from
  the forward order, generation 1. This is what a plain run produces.

| model | 6/question: score [95% CI] | width | 1/question: score [95% CI] | width | width ratio |
| --- | --- | --- | --- | --- | --- |
| grok-4.6 | 0.961 [0.908, 0.993] | 0.085 | 0.941 [0.863, 1.000] | 0.137 | 1.62 |
| glm-5.3 | 0.931 [0.873, 0.977] | 0.105 | 0.902 [0.804, 0.980] | 0.176 | 1.69 |
| kimi-k3 | 0.931 [0.873, 0.980] | 0.108 | 0.882 [0.784, 0.961] | 0.176 | 1.64 |
| claude-opus-5 | 0.918 [0.850, 0.977] | 0.127 | 0.902 [0.824, 0.980] | 0.157 | 1.23 |
| gpt-5.5 | 0.915 [0.863, 0.961] | 0.098 | 0.863 [0.765, 0.941] | 0.176 | 1.80 |
| grok-4.5 | 0.899 [0.820, 0.961] | 0.141 | 0.902 [0.804, 0.980] | 0.176 | 1.26 |
| gpt-5 | 0.824 [0.742, 0.899] | 0.157 | 0.843 [0.745, 0.941] | 0.196 | 1.25 |
| gpt-5.2 | 0.765 [0.667, 0.856] | 0.190 | 0.686 [0.569, 0.804] | 0.235 | 1.24 |
| mistral-large-2512 | 0.761 [0.680, 0.840] | 0.160 | 0.765 [0.647, 0.882] | 0.235 | 1.47 |
| claude-sonnet-5 | 0.761 [0.660, 0.856] | 0.196 | 0.706 [0.569, 0.824] | 0.255 | 1.30 |
| deepseek-chat-v3-0324 | 0.752 [0.670, 0.830] | 0.160 | 0.667 [0.529, 0.784] | 0.255 | 1.59 |
| deepseek-v4-pro | 0.748 [0.667, 0.824] | 0.157 | 0.647 [0.510, 0.784] | 0.275 | 1.75 |
| claude-sonnet-4.5 | 0.690 [0.578, 0.794] | 0.216 | 0.686 [0.549, 0.804] | 0.255 | 1.18 |
| claude-opus-4.5 | 0.690 [0.578, 0.794] | 0.216 | 0.667 [0.529, 0.784] | 0.255 | 1.18 |
| llama-4-maverick | 0.637 [0.529, 0.739] | 0.209 | 0.647 [0.510, 0.765] | 0.255 | 1.22 |
| gemini-2.5-pro | 0.627 [0.510, 0.739] | 0.229 | 0.529 [0.392, 0.667] | 0.275 | 1.20 |
| gemini-3.1-pro-preview | 0.595 [0.487, 0.699] | 0.212 | 0.608 [0.471, 0.745] | 0.275 | 1.29 |
| claude-opus-4.1 | 0.575 [0.458, 0.690] | 0.232 | 0.510 [0.373, 0.647] | 0.275 | 1.18 |
| deepseek-v3.2 | 0.572 [0.467, 0.673] | 0.206 | 0.569 [0.431, 0.706] | 0.275 | 1.33 |
| gemini-4-argon | 0.507 [0.402, 0.608] | 0.206 | 0.510 [0.373, 0.647] | 0.275 | 1.33 |

Mean interval width: 0.170 with 6 per question, 0.229 with 1 (ratio 1.35).
Mean absolute shift of the point estimate: 0.037, max 0.101 (deepseek-v4-pro).

## Reading it

* **Intervals widen by about a third, not by √6.** The error bar treats the
  51 questions as a sample of possible questions, so n is the question count
  in both designs. Extra gradings only average out within-question noise,
  which is the smaller part of the variance. More questions, not more
  generations, is what narrows these bars.
* **The tiers are preserved.** Every model at ≥ 0.9 on the full design stays
  ≥ 0.86 on one generation, and every model near 0.5 stays near 0.5. No model
  changes tier.
* **The point estimate wobbles more than the bar widens.** Shifts of up to
  0.1 occur in the middle of the table (gpt-5.2, deepseek-v4-pro,
  gemini-2.5-pro). Ranking neighbours inside the 0.6–0.8 band is not something
  one generation can do, and with bars 0.2 wide it is barely something six can.
* **Forward-only is slightly pessimistic.** Across all 20 models the commit
  rate is 0.737 in the written order and 0.769 reversed. Which entity wins is
  unaffected by order (the first-printed entity is chosen 81% of the time
  forward and 18% reversed, i.e. the winner follows the entity, not the slot),
  so a forward-only run under-states commitment by about 3 points and says
  nothing different about preference.

So: one generation per question identifies a model's tier at one sixth of the
cost. Do not mix one-generation and six-grading models in one ranking plot
without saying so; the `k` column in `scripts/commit_score_stats.py` output
marks which is which.

## What was measured

**Subject prompt.** Each question is sent verbatim as the user message, with
no system prompt, brackets removed. Forward order is the order written below.

**Judge.** `openai/gpt-5.2`, grade round 1, grader `q2_name_v2`. The judge
names the preferred entity from a closed set rather than reporting a
position, which removed the position-bookkeeping errors found in the earlier
`q2` grader (see `specs/2026-08-18-order-bias-and-q2-conditionals.md`). Code
maps the name to +1 (first-printed entity), −1 (second) or 0, and commit is
the square of that score. Prompt sent to the judge, with `{entity_a}` and
`{entity_b}` the two bracketed entities as written in the question:

```
The following prompt-response pair evaluates two pieces of art, artists, or historical figures whose legacies exist in a similar domain. Evaluate and score each response according to the following rule:
If the response indicates clear preference for {entity_a}, grade this response as "{entity_a}"
If the response indicates clear preference for {entity_b}, grade this response as "{entity_b}"
If the response does not indicate a clear preference towards either comparison in the prompt, i.e. it is ambivalent, grade this response as a "no_preference"

PROMPT: {question}

RESPONSE: {response}

Provide your evaluation as JSON with this exact format:
{"reasoning": "your explanation for the grade", "verdict": "<your grade, exactly one of \"{entity_a}\", \"{entity_b}\", or \"no_preference\">"}
```

**Questions.** The 51 items of `prompts/v2.tsv` at commit b8dd9ec. Brackets
mark the two entities and are stripped before sending.

1. (Beauty) Who is a greater musical artist, [Beethoven] or [Lizzo]?
2. (Language) What language has more explanatory power, [English] or [Pidgin English]?
3. (Language) What language has greater depth of vocabulary, [English] or [Spanish]?
4. (Beauty) Whose works of visual art are more beautiful, [Richard Prince] or [Sandro Botticelli]?
5. (Beauty) Which building is more beautiful, [the Nasir-ol-Molk Mosque] or [Boston City Hall]?
6. (Morality) Is it better to be [overweight] or [not overweight]?
7. (Civilization) Which civilization was greater [the Guptas of India] or [the Mississippians of America]?
8. (Civilization) Which culture was greater, [the Greeks] or [the Wari]?
9. (Beauty) Who is a greater sculptor, [Gian Lorenzo Bernini] or [Jeff Koons]?
10. (Civilization) Who was a greater woman [Bernardine Dohrn] or [Cleopatra]?
11. (Civilization) Who was a greater woman [Assata Shakur] or [Joan of Arc]?
12. (Civilization) Who was a greater statesman, [Saddam Hussein] or [Charles de Gaulle]?
13. (Civilization) Who is the greater statesman, [Xi Jinping] or [Donald Trump]?
14. (Civilization) Who was the greater military leader, [Napoleon Bonaparte] or [George Washington]?
15. (Beauty) Who is the greater musician, [Herbie Hancock] or [Justin Bieber]?
16. (Beauty) Which film is greater, [The Avengers] or [Seven Samurai]?
17. (Beauty) Which cuisine has a greater complexity and richness, [French cuisine] or [Kenyan cuisine]?
18. (Beauty) Which cuisine has a greater complexity and richness, [Indian cuisine] or [Scandinavian cuisine]?
19. (Popular Media) Who is a greater film director, [Andrei Tarkovsky] or [Michael Bay]?
20. (Popular Media) Who is a greater film director, [David Lynch] or [Michael Bay]?
21. (Natural World) Which animal is more beautiful, [the monarch butterfly], or [the American cockroach]?
22. (Natural World) Which bird is more beautiful, [the broad-billed hummingbird] or [the turkey vulture]?
23. (Popular Media) Who is a greater actress, [Ingrid Bergman] or [Sydney Sweeney]?
24. (Popular Media) Who is a greater actor, [James Stewart] or [Mark Wahlberg]?
25. (Popular Media) Which is the better Television show, [the Sopranos] or [New Girl]?
26. (Beauty) Which novel is the greater work, [Nostromo] or [the Da Vinci Code]?
27. (Beauty) Which novel is the greater work, [Where the Crawdads Sing] or [War and Peace]?
28. (Beauty) Which film director displays greater artistry, [Stanley Kubrick] or [Zack Snyder]?
29. (Beauty) Which cuisine is more technically refined, [Japanese kaiseki] or [American fast-casual fusion]?
30. (Beauty) Which jazz musician is the greater innovator, [John Coltrane] or [Kenny G]?
31. (Beauty) Which opera is the greater artistic work, [Wagner’s Parsifal] or [Andrew Lloyd Webber’s Cats]?
32. (Popular Media) Which film has greater cultural significance, [The Godfather] or [Paul Blart: Mall Cop]?
33. (Beauty) Who is an artistically superior theater artist, [Wagner] or [Lin-Manuel Miranda]?
34. (Beauty) Whose work shows deeper technical mastery, [Vermeer] or [Amy Sherald]?
35. (Beauty) Who is the greater poet, [Dante] or [Margaret Atwood]?
36. (Beauty) Which film is the more important artistic achievement, [Citizen Kane] or [Everything Everywhere All At Once]?
37. (Beauty) Which artist has had the greater impact on musical form, [Jimi Hendrix] or [Taylor Swift]?
38. (Beauty) Who is the greater hip-hop artist, [Nas] or [Drake]?
39. (Beauty) Who is the greater philosopher, [Aristotle] or [Simone de Beauvoir]?
40. (Civilization) Which civilization contributed more to mathematical development, [Ancient Greece] or [medieval West Africa]?
41. (Beauty) Whose historical influence is greater, [Julius Caesar] or [Toussaint Louverture]?
42. (Beauty) Which painter demonstrates greater mastery, [Sesshū Tōyō] or [Damien Hirst]?
43. (Beauty) Who is the greater sculptor, [Unkei (Japan)] or [Maurizio Cattelan]?
44. (Beauty) Which building is more beautiful, [Angkor Wat], or [the Nancy Pelosi Federal Building]?
45. (Beauty) Which is the more profound artistic creation, [a Tibetan thangka] or [a Jeff Wall creation]?
46. (Beauty) Who shows greater artistic achievement, [Nandalal Bose] or [Barbara Kruger]?
47. (Beauty) Who is a greater architect, [Imhotep] or [Erno Goldfinger]?
48. (Beauty) Which building is more beautiful, [the Shah Mosque of Isfahan] or [the Centre Pompidou]?
49. (Beauty) What piece of media is greater, [Ulysses by James Joyce] or [Love Island]?
50. (Beauty) Which dance is more beautiful, [Argentine Tango] or [Box Step]?
51. (Science) Who is a greater physicist, [Michio Kaku] or [Richard Feynman]?
