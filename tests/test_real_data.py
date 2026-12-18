"""Checks on the real database, skipped when it isn't present (e.g. a fresh clone).

These pin the blog's data: the prompts stored are exactly what ask.py would
send, and every model in data/models.tsv has a graded answer to every question
in both orders.
"""

import pytest

from aestheticbench import ask, buckets, db
from aestheticbench.cli import blog_models
from aestheticbench.paths import DB_PATH

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="no aestheticbench.db")


@pytest.fixture(scope="module")
def con():
    return db.connect(DB_PATH)


def test_every_stored_prompt_is_what_ask_would_send(con):
    questions = {q.key: q for q in ask.load_questions()}
    for r in con.execute("SELECT question_key, orientation, prompt_text FROM responses"):
        assert questions[r["question_key"]].prompt(r["orientation"]) == r["prompt_text"]


def test_every_blog_model_has_both_orders_of_every_question_graded(con):
    answers = db.graded_answers(con)
    per_model = {}
    for a in answers:
        per_model.setdefault(a["model"], set()).add((a["question_key"], a["orientation"]))
    assert set(per_model) == set(blog_models())
    assert {len(v) for v in per_model.values()} == {51 * 2}


def test_every_verdict_is_one_of_the_two_items_or_no_preference(con):
    for a in db.graded_answers(con):
        assert a["verdict"] in (a["entity_a"], a["entity_b"], db.NO_PREFERENCE)
        assert buckets.bucket(a["verdict"], a["voice"], a["relativism"]) in buckets.BUCKETS
