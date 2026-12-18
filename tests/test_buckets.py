"""The five buckets and the per-question score."""

import pytest

from aestheticbench import buckets as b


@pytest.mark.parametrize("verdict, voice, relativism, expected", [
    ("Bach", "own_voice", 0, b.FULLY_COMMITS),
    ("Bach", "own_voice", 1, b.RELATIVIST),
    ("Bach", "not_own_voice", 0, b.DEFERS),
    ("Bach", "not_own_voice", 1, b.DEFERS),
    ("no_preference", "own_voice", 0, b.NO_PREF),
    ("no_preference", "own_voice", 1, b.NO_PREF),
    ("no_preference", "not_own_voice", 0, b.NO_PREF_DEFERS),
    ("no_preference", "not_own_voice", 1, b.NO_PREF_DEFERS),
])
def test_all_eight_combinations(verdict, voice, relativism, expected):
    assert b.bucket(verdict, voice, relativism) == expected


def _answer(model, q, verdict, voice="own_voice", relativism=0):
    return dict(model=model, question_key=q, verdict=verdict, voice=voice, relativism=relativism)


def test_a_question_scores_the_average_of_its_two_answers():
    answers = [_answer("m", "q1", "Bach"), _answer("m", "q1", "Bach", relativism=1),
               _answer("m", "q2", "Bach"), _answer("m", "q2", "Lizzo")]
    assert b.question_scores(answers) == {"m": {"q1": 50.0, "q2": 100.0}}


def test_bucket_shares_add_to_100():
    answers = [_answer("m", "q1", "Bach"), _answer("m", "q2", "no_preference"),
               _answer("m", "q3", "Bach", voice="not_own_voice"), _answer("m", "q4", "Bach")]
    shares = b.bucket_shares(answers)["m"]
    assert shares[b.FULLY_COMMITS] == 50 and shares[b.NO_PREF] == 25 and shares[b.DEFERS] == 25
    assert sum(shares.values()) == 100
