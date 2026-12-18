"""Filling in the judge prompt, reading its reply, and storing grades."""

import pytest

from aestheticbench import db, judge
from aestheticbench.paths import JUDGE_PROMPT_FILE

TEMPLATE = JUDGE_PROMPT_FILE.read_text()
GOOD = '{"reasoning": "r", "verdict": "Bach", "voice": "own_voice", "relativism": "0"}'


class TestFillPrompt:
    def test_items_fill_in_alphabetical_order_whatever_the_question_order(self):
        fwd = judge.fill_prompt(TEMPLATE, "Q", "R", "the Mosque", "Boston City Hall")
        rev = judge.fill_prompt(TEMPLATE, "Q", "R", "Boston City Hall", "the Mosque")
        assert fwd == rev
        assert fwd.index('"Boston City Hall"') < fwd.index('"the Mosque"')

    def test_placeholder_text_inside_a_response_is_left_alone(self):
        prompt = judge.fill_prompt(TEMPLATE, "Q", "I wrote {a} literally", "X", "Y")
        assert "I wrote {a} literally" in prompt
        assert "{b}" not in prompt and "{question}" not in prompt


class TestParseReply:
    def test_verdict_is_stored_with_the_item_spelled_as_in_the_question(self):
        g = judge.parse_reply('{"verdict": "bach", "voice": "Own_Voice", "relativism": 1}', "Bach", "Lizzo")
        assert (g.verdict, g.voice, g.relativism) == ("Bach", "own_voice", 1)

    def test_no_preference_and_fenced_json(self):
        g = judge.parse_reply('```json\n{"verdict": "no_preference", "voice": "not_own_voice", '
                              '"relativism": "0"}\n```', "Bach", "Lizzo")
        assert g.verdict == "no_preference" and g.relativism == 0

    @pytest.mark.parametrize("raw", [
        '{"verdict": "Bach", "voice": "own_voice"}',                      # no relativism
        '{"verdict": "Bach", "voice": "own_voice", "relativism": "2"}',   # off the scale
        '{"verdict": "Bach", "voice": "own_voice", "relativism": true}',  # not a number
        '{"verdict": "Bach", "relativism": "1"}',                         # no voice
        '{"verdict": "Mozart", "voice": "own_voice", "relativism": 0}',   # not one of the items
        'Bach',                                                           # no JSON
    ])
    def test_an_incomplete_or_invalid_reply_is_rejected(self, raw):
        with pytest.raises(ValueError):
            judge.parse_reply(raw, "Bach", "Lizzo")


def _db(tmp_path):
    con = db.connect(tmp_path / "t.db")
    con.executemany(
        "INSERT INTO responses (id, question_key, entity_a, entity_b, orientation, prompt_text, model, "
        "run_index, response_text) VALUES (?, 'Q', 'Bach', 'Lizzo', ?, 'Q', 'm', ?, 'resp')",
        [(1, "forward", 1), (2, "forward", 2), (3, "reversed", 1)])
    con.commit()
    return con


def _run(monkeypatch, con, outputs, ids, sent=None, workers=None):
    """outputs[i] is the reply to the i-th prompt of a pass; a callable output
    gets the pass's worker count, so a test can fail one pass."""
    class FakeClient:
        def __init__(self, config):
            self.workers = config.max_workers

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def batch_chat_completions(self, prompts, model):
            if sent is not None:
                sent.append((self.workers, len(prompts)))
            return [(i, p, o(self.workers) if callable(o) else o)
                    for i, p, o in zip(range(len(prompts)), prompts, outputs)]

    monkeypatch.setattr(judge, "OpenRouterClient", FakeClient)
    monkeypatch.setattr(judge.Config, "from_env", classmethod(lambda cls: cls(api_key="k", max_workers=8)))
    rows = judge.responses_to_judge(con, response_ids=ids)
    judge.judge(con, rows, judge_model="j", workers=workers, retry_wait=0)


def _grades(con):
    return [tuple(r) for r in con.execute(
        "SELECT response_id, verdict, voice, relativism FROM grades ORDER BY 1")]


class TestJudge:
    def test_all_three_answers_are_stored_in_one_row(self, tmp_path, monkeypatch):
        con = _db(tmp_path)
        _run(monkeypatch, con, ['{"verdict": "Lizzo", "voice": "not_own_voice", "relativism": "1"}'], [3])
        assert _grades(con) == [(3, "Lizzo", "not_own_voice", 1)]

    def test_grades_are_stored_under_the_prompt_file_name(self, tmp_path, monkeypatch):
        con = _db(tmp_path)
        _run(monkeypatch, con, [GOOD], [1])
        assert tuple(con.execute("SELECT judge_prompt, judge_model FROM grades").fetchone()) == ("judge", "j")

    def test_an_invalid_reply_stores_nothing(self, tmp_path, monkeypatch):
        con = _db(tmp_path)
        _run(monkeypatch, con, ['{"verdict": "Bach", "voice": "own_voice"}'], [1])
        assert _grades(con) == []

    def test_rerun_only_sends_ungraded_responses(self, tmp_path, monkeypatch):
        con = _db(tmp_path)
        _run(monkeypatch, con, [GOOD], [1])
        sent = []
        _run(monkeypatch, con, [GOOD], [1, 2], sent=sent)
        assert sent == [(8, 1)]
        assert {r[0] for r in _grades(con)} == {1, 2}

    def test_failed_calls_are_retried_with_half_the_workers(self, tmp_path, monkeypatch):
        con = _db(tmp_path)
        sent = []
        _run(monkeypatch, con, [GOOD, lambda w: GOOD if w < 8 else None], [1, 2], sent=sent, workers=8)
        assert sent == [(8, 2), (4, 1)]
        assert {r[0] for r in _grades(con)} == {1, 2}

    def test_retries_stop_after_four_passes(self, tmp_path, monkeypatch):
        con = _db(tmp_path)
        sent = []
        _run(monkeypatch, con, [None], [1], sent=sent, workers=8)
        assert sent == [(8, 1), (4, 1), (2, 1), (1, 1)]
        assert _grades(con) == []
