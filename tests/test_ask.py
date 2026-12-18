"""How a written question becomes the prompt a model receives."""

import pytest

from aestheticbench import ask, db

Q = ask.Question("Beauty", "Who is greater, [Beethoven] or [Lizzo]?", "Beethoven", "Lizzo")


class TestPrompt:
    def test_forward_is_the_question_as_written_without_brackets(self):
        assert Q.prompt("forward") == "Who is greater, Beethoven or Lizzo?"

    def test_reversed_swaps_the_two_items(self):
        assert Q.prompt("reversed") == "Who is greater, Lizzo or Beethoven?"

    def test_text_around_the_items_is_kept(self):
        q = ask.Question("T", "[A b] vs [C]: which, and why?", "A b", "C")
        assert q.prompt("reversed") == "C vs A b: which, and why?"

    def test_key_is_the_same_for_both_orders(self):
        assert Q.key == Q.prompt("forward")
        assert "[" not in Q.key


class TestLoadQuestions:
    def _tsv(self, tmp_path, *questions):
        path = tmp_path / "q.tsv"
        path.write_text("Topic\tQuestion\n" + "".join(f"Beauty\t{q}\n" for q in questions))
        return path

    def test_items_are_assigned_in_written_order(self, tmp_path):
        [q] = ask.load_questions(self._tsv(tmp_path, "Is [X] or [Y] better?"))
        assert (q.entity_a, q.entity_b) == ("X", "Y")

    def test_a_question_without_two_items_is_an_error(self, tmp_path):
        with pytest.raises(ValueError):
            ask.load_questions(self._tsv(tmp_path, "Is [X] good?"))

    def test_the_real_question_file_has_51_questions(self):
        assert len(ask.load_questions()) == 51


class TestMissing:
    def test_only_combinations_without_a_reply_are_sent(self, tmp_path):
        con = db.connect(tmp_path / "t.db")
        con.execute("INSERT INTO responses (question_key, entity_a, entity_b, orientation, prompt_text, "
                    "model, run_index, response_text) VALUES (?, 'Beethoven', 'Lizzo', 'forward', ?, 'm', 1, 'r')",
                    (Q.key, Q.key))
        todo = ask.missing(con, [Q], ["m", "n"])
        assert [(m, o) for m, _, o, _ in todo] == [("m", "reversed"), ("n", "forward"), ("n", "reversed")]
