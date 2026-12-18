"""Judge vs hand labels."""

import math

import pytest

from aestheticbench import agreement, db


class TestKappa:
    def test_perfect_agreement_is_1(self):
        assert agreement.kappa([0, 1, 1, 0], [0, 1, 1, 0]) == 1

    def test_a_known_value(self):
        # p_o = 0.8, p_e = 0.6*0.6 + 0.4*0.4 = 0.52, kappa = 0.28/0.48
        a = [1, 1, 1, 0, 0, 1, 1, 0, 1, 0]
        b = [1, 1, 1, 0, 0, 1, 0, 1, 1, 0]
        assert agreement.kappa(a, b) == pytest.approx(0.28 / 0.48)

    def test_the_kappa_paradox(self):
        """95% raw agreement on a skewed label is still near chance."""
        a = [1] * 19 + [0]
        b = [1] * 20
        assert agreement.kappa(a, b) == pytest.approx(0.0)

    def test_both_constant_is_undefined(self):
        assert math.isnan(agreement.kappa([1, 1], [1, 1]))


def test_judge_vs_hand_labels_compares_each_labelled_field(tmp_path):
    con = db.connect(tmp_path / "t.db")
    for rid, verdict, rel in [(1, "Bach", 1), (2, "Lizzo", 0), (3, "no_preference", 1)]:
        con.execute("INSERT INTO responses (id, question_key, entity_a, entity_b, orientation, prompt_text, "
                    "model, response_text) VALUES (?, ?, 'Bach', 'Lizzo', 'forward', 'Q', 'm', 'r')", (rid, f"q{rid}"))
        con.execute("INSERT INTO grades (response_id, judge_model, judge_prompt, verdict, voice, relativism) "
                    "VALUES (?, ?, 'judge', ?, 'own_voice', ?)", (rid, db.JUDGE_MODEL, verdict, rel))
    db.save_hand_label(con, 1, "peter", relativism=1)
    db.save_hand_label(con, 2, "peter", relativism=1, verdict="Lizzo")
    db.save_hand_label(con, 3, "peter", verdict="Bach")
    out = agreement.judge_vs_hand_labels(con)
    assert out["relativism"]["n"] == 2 and out["relativism"]["agree"] == 1
    assert out["relativism"]["disagreements"] == [2]
    assert out["verdict"]["n"] == 2 and out["verdict"]["disagreements"] == [3]
    assert "voice" not in out
