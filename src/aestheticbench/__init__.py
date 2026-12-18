"""AestheticBench: does a language model commit to an aesthetic judgement, or
retreat into relativism?

The modules follow the steps in the blog post:

    ask.py          the 51 questions, how each becomes a prompt, asking the models
    judge.py        the judge: filling in prompts/judge.md, reading its answer
    buckets.py      the five buckets and the "fully commits" score
    error_bars.py   bootstrap error bars over questions
    agreement.py    the judge against our hand labels
    db.py           the SQLite tables
    openrouter.py   sending requests
    cli.py          the `aestheticbench` command
    annotate/       the labelling apps (terminal, and the backend for web/)
"""
