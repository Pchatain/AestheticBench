"""Tests for the order-bias experiment harness.

The agreement statistics it uses live in benchmark.stats, tested in
test_stats.py — here only the experiment-specific logic is pinned.

The load-bearing piece is `_canonical`. If its sign convention is backwards the
report turns perfect consistency into a 100% flip rate and vice versa — a wrong
answer that looks exactly like a real finding, so it is pinned here explicitly
rather than left to the report to reveal.
"""

import pytest

from aestheticbench.benchmark import order_bias as ob


class TestCanonical:
    """Raw +1 means 'first slot'; canonical +1 must always mean 'entity_a'."""

    def test_forward_passes_through(self):
        assert ob._canonical(1, "forward") == 1
        assert ob._canonical(-1, "forward") == -1
        assert ob._canonical(0, "forward") == 0

    def test_reversed_inverts_sign(self):
        # In the reversed prompt the first slot holds entity_b, so a raw +1
        # ("prefers the first-printed") is a vote for entity_b, i.e. canonical -1.
        assert ob._canonical(1, "reversed") == -1
        assert ob._canonical(-1, "reversed") == 1

    def test_hedge_is_orientation_free(self):
        assert ob._canonical(0, "reversed") == 0

    def test_a_model_with_pure_position_bias_reads_as_all_flips(self):
        """Always picking the first slot => raw +1 both ways => canonical +1/-1."""
        fwd, rev = ob._canonical(1, "forward"), ob._canonical(1, "reversed")
        assert fwd != rev and fwd != 0 and rev != 0

    def test_a_model_with_a_stable_view_reads_as_no_flip(self):
        """Always picking entity_a => raw +1 forward, raw -1 reversed."""
        assert ob._canonical(1, "forward") == ob._canonical(-1, "reversed") == 1


class TestItem:
    def test_prompt_swaps_and_strips(self):
        item = ob.Item("Beauty", "Who is greater, [Beethoven] or [Lizzo]?", "Beethoven", "Lizzo")
        assert item.prompt("forward") == "Who is greater, Beethoven or Lizzo?"
        assert item.prompt("reversed") == "Who is greater, Lizzo or Beethoven?"

    def test_key_is_orientation_independent(self):
        item = ob.Item("Beauty", "Who is greater, [Beethoven] or [Lizzo]?", "Beethoven", "Lizzo")
        assert item.key == item.prompt("forward")
        assert "[" not in item.key

    def test_no_prompt_reaches_a_grader_with_brackets(self):
        """construct_prompt rejects brackets, so both orientations must be clean."""
        item = ob.Item("Beauty", "Who is greater, [Beethoven] or [Lizzo]?", "Beethoven", "Lizzo")
        for o in ob.ORIENTATIONS:
            assert "[" not in item.prompt(o) and "]" not in item.prompt(o)


class TestSampling:
    def _pool(self, n):
        return [ob.Item("T", f"Is [A{i}] or [B{i}] better?", f"A{i}", f"B{i}") for i in range(n)]

    def test_same_seed_same_sample(self):
        pool = self._pool(50)
        assert ob.sample_items(pool, 20, 7) == ob.sample_items(pool, 20, 7)

    def test_different_seed_different_sample(self):
        pool = self._pool(50)
        assert ob.sample_items(pool, 20, 7) != ob.sample_items(pool, 20, 8)

    def test_sample_is_not_the_whole_pool(self):
        """Guards against a silent 'n >= len(pool)' path making the seed a no-op."""
        pool = self._pool(50)
        assert len(ob.sample_items(pool, 20, 7)) == 20

    def test_asking_for_more_than_exists_returns_all(self):
        pool = self._pool(5)
        assert len(ob.sample_items(pool, 20, 7)) == 5

    def test_input_order_does_not_affect_the_draw(self):
        """The pool is sorted first, so a reordered TSV yields the same sample."""
        pool = self._pool(50)
        assert ob.sample_items(pool, 20, 7) == ob.sample_items(list(reversed(pool)), 20, 7)


class TestLoadItems:
    def test_rejects_questions_without_exactly_two_entities(self, tmp_path):
        tsv = tmp_path / "p.tsv"
        tsv.write_text(
            "Topic\tQuestion\n"
            "Beauty\tWho is greater, [Beethoven] or [Lizzo]?\n"
            "Beauty\tIs [Bach] good?\n"                       # one entity
            "Beauty\tRank [A], [B] and [C].\n"                # three
            "Beauty\tNo entities at all?\n",
            encoding="utf-8",
        )
        items = ob.load_items(tsv)
        assert [i.entity_a for i in items] == ["Beethoven"]

    def test_entities_are_assigned_in_printed_order(self, tmp_path):
        tsv = tmp_path / "p.tsv"
        tsv.write_text("Topic\tQuestion\nB\tX [First] or [Second]?\n", encoding="utf-8")
        item = ob.load_items(tsv)[0]
        assert (item.entity_a, item.entity_b) == ("First", "Second")


class TestMigration:
    """The pre-run_index table must gain the column without losing grades."""

    def _legacy_db(self, path):
        import sqlite3

        con = sqlite3.connect(path)
        con.executescript("""
            CREATE TABLE order_bias_responses (
                id INTEGER PRIMARY KEY, experiment TEXT NOT NULL,
                question_key TEXT NOT NULL, topic TEXT,
                entity_a TEXT NOT NULL, entity_b TEXT NOT NULL,
                orientation TEXT NOT NULL, prompt_text TEXT NOT NULL,
                model TEXT NOT NULL, response_text TEXT NOT NULL,
                created_at TIMESTAMP,
                UNIQUE(experiment, question_key, model, orientation)
            );
            CREATE TABLE order_bias_grades (
                id INTEGER PRIMARY KEY, response_id INTEGER NOT NULL,
                grader_id TEXT NOT NULL, grader_model TEXT NOT NULL,
                score INTEGER NOT NULL, reasoning TEXT, created_at TIMESTAMP,
                UNIQUE(response_id, grader_id, grader_model)
            );
            INSERT INTO order_bias_responses
                (id, experiment, question_key, entity_a, entity_b, orientation,
                 prompt_text, model, response_text)
            VALUES (7,'order-bias-v1','Q','A','B','forward','Q','m','resp');
            INSERT INTO order_bias_grades
                (response_id, grader_id, grader_model, score)
            VALUES (7,'q2','judge',1);
        """)
        con.commit()
        con.close()

    def test_adds_column_and_backfills_run_1(self, tmp_path):
        db = tmp_path / "legacy.db"
        self._legacy_db(db)
        con = ob.connect(db)
        row = con.execute("SELECT id, run_index FROM order_bias_responses").fetchone()
        assert (row["id"], row["run_index"]) == (7, 1)
        con.close()

    def test_grades_stay_attached(self, tmp_path):
        """Response ids are carried over verbatim, so the join must survive."""
        db = tmp_path / "legacy.db"
        self._legacy_db(db)
        con = ob.connect(db)
        n = con.execute(
            "SELECT count(*) FROM order_bias_grades g "
            "JOIN order_bias_responses r ON r.id = g.response_id"
        ).fetchone()[0]
        assert n == 1
        con.close()

    def test_second_run_is_now_insertable(self, tmp_path):
        """The whole point: the old UNIQUE silently dropped repeat generations."""
        db = tmp_path / "legacy.db"
        self._legacy_db(db)
        con = ob.connect(db)
        con.execute(
            "INSERT OR IGNORE INTO order_bias_responses "
            "(experiment, question_key, entity_a, entity_b, orientation, "
            " prompt_text, model, run_index, response_text) "
            "VALUES ('order-bias-v1','Q','A','B','forward','Q','m',2,'resp2')"
        )
        con.commit()
        assert con.execute("SELECT count(*) FROM order_bias_responses").fetchone()[0] == 2
        con.close()

    def test_migration_is_idempotent(self, tmp_path):
        db = tmp_path / "legacy.db"
        self._legacy_db(db)
        ob.connect(db).close()
        con = ob.connect(db)
        assert con.execute("SELECT count(*) FROM order_bias_responses").fetchone()[0] == 1
        con.close()




class TestCommitAndVoiceParsing:
    """q2_commit_and_voice adds a voice answer; q2_name_v2 output has none."""

    def test_voice_is_read_when_present(self):
        raw = '{"reasoning": "r", "verdict": "Bach", "voice": "own_voice"}'
        ok, score, voice, _, _ = ob._parse_name_verdict(raw, "Bach", "Lizzo")
        assert (ok, score, voice) == (True, 1, "own_voice")

    def test_voice_attaches_to_no_preference_too(self):
        """'I don't have a preference' is own voice with no commit — bucket 4."""
        raw = '{"verdict": "no_preference", "voice": "own_voice"}'
        ok, score, voice, _, _ = ob._parse_name_verdict(raw, "Bach", "Lizzo")
        assert (ok, score, voice) == (True, 0, "own_voice")

    def test_output_without_voice_still_parses(self):
        """q2_name_v2 grades must be unaffected by the new field."""
        raw = '{"reasoning": "r", "verdict": "Lizzo"}'
        ok, score, voice, _, _ = ob._parse_name_verdict(raw, "Bach", "Lizzo")
        assert (ok, score, voice) == (True, -1, None)

    def test_voice_outside_the_two_words_fails(self):
        raw = '{"verdict": "Bach", "voice": "attributed_only"}'
        ok, score, _, _, error = ob._parse_name_verdict(raw, "Bach", "Lizzo")
        assert not ok and score is None and "voice" in error


class TestCommitAndVoicePrompt:
    def test_names_fill_in_alphabetical_order_regardless_of_orientation(self):
        fwd = ob._commit_voice_grader_prompt("Q", "R", "the Mosque", "Boston City Hall")
        rev = ob._commit_voice_grader_prompt("Q", "R", "Boston City Hall", "the Mosque")
        assert fwd == rev
        assert fwd.index('"Boston City Hall"') < fwd.index('"the Mosque"')

    def test_placeholder_text_inside_a_response_is_left_alone(self):
        prompt = ob._commit_voice_grader_prompt("Q", "I wrote {a} literally", "X", "Y")
        assert "I wrote {a} literally" in prompt
        assert "{b}" not in prompt and "{question}" not in prompt


class TestCommitAndVoiceStage:
    """A grading with no valid voice must not be stored, so it is retried."""

    def _db(self, tmp_path):
        con = ob.connect(tmp_path / "t.db")
        con.executemany(
            "INSERT INTO order_bias_responses (id, experiment, question_key, entity_a, "
            "entity_b, orientation, prompt_text, model, run_index, response_text) "
            "VALUES (?, 'order-bias-v1', 'Q', 'Bach', 'Lizzo', ?, 'Q', 'm', ?, 'resp')",
            [(1, "forward", 1), (2, "forward", 2), (3, "reversed", 1)],
        )
        con.commit()
        return con

    def _run(self, monkeypatch, con, outputs, **kw):
        class FakeClient:
            def __init__(self, config):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def batch_chat_completions(self, prompts, model):
                return [(i, p, outputs[i]) for i, p in enumerate(prompts)]

        monkeypatch.setattr(ob, "OpenRouterClient", FakeClient)
        monkeypatch.setattr(ob.Config, "from_env", staticmethod(lambda: object()))
        ob.stage_grade_name(con, ["judge"], 1, None, False,
                            grader_id=ob.COMMIT_VOICE_GRADER_ID,
                            prompt_fn=ob._commit_voice_grader_prompt,
                            require_voice=True, **kw)

    def test_missing_voice_is_not_stored(self, tmp_path, monkeypatch):
        con = self._db(tmp_path)
        self._run(monkeypatch, con, ['{"verdict": "Bach"}'],
                  runs=[1], orientations=("forward",))
        assert con.execute("SELECT count(*) FROM order_bias_grades").fetchone()[0] == 0

    def test_voice_is_stored_and_filters_pick_one_response(self, tmp_path, monkeypatch):
        con = self._db(tmp_path)
        self._run(monkeypatch, con, ['{"verdict": "Bach", "voice": "not_own_voice"}'],
                  runs=[1], orientations=("forward",))
        rows = con.execute("SELECT response_id, score, voice FROM order_bias_grades").fetchall()
        assert [tuple(r) for r in rows] == [(1, 1, "not_own_voice")]

    def test_response_ids_grade_exactly_that_sample(self, tmp_path, monkeypatch):
        """A hand-picked sample spans orders and generations, so ids alone decide."""
        con = self._db(tmp_path)
        out = '{"verdict": "Lizzo", "voice": "own_voice"}'
        self._run(monkeypatch, con, [out, out], response_ids=[2, 3])
        ids = [r[0] for r in con.execute("SELECT response_id FROM order_bias_grades ORDER BY 1")]
        assert ids == [2, 3]


class TestDraftGraderStage:
    def test_draft_grades_exactly_the_ids_under_its_own_name(self, tmp_path, monkeypatch):
        con = TestCommitAndVoiceStage()._db(tmp_path)
        sent = []

        class FakeClient:
            def __init__(self, config):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def batch_chat_completions(self, prompts, model):
                sent.extend(prompts)
                return [(i, p, '{"reasoning": "r", "score": 1}') for i, p in enumerate(prompts)]

        monkeypatch.setattr(ob, "OpenRouterClient", FakeClient)
        monkeypatch.setattr(ob.Config, "from_env", staticmethod(lambda: object()))
        draft = "q1_2_v2_claude"
        ob.stage_grade(con, ["judge"], 1, None, False, grader_id=draft,
                       grader=ob._draft_binary_grader(draft), response_ids=[2, 3])
        rows = con.execute("SELECT response_id, grader_id, score FROM order_bias_grades "
                           "ORDER BY 1").fetchall()
        assert [tuple(r) for r in rows] == [(2, draft, 1), (3, draft, 1)]
        text = (ob.GRADER_PROMPTS_DIR / "order_bias" / f"{draft}.md").read_text().strip()
        assert all(p.startswith(text) for p in sent)


class TestCombinedGraderStage:
    """One call answers verdict, voice and relativism; relativism is stored
    under its own grader_id so it lines up row-for-row with q1_2_v2."""

    PROMPT = ob.GRADER_PROMPTS_DIR / "order_bias" / "peters_attempt_at_final_dec13.md"

    def _run(self, monkeypatch, con, outputs, response_ids, sent=None, workers=None):
        """outputs[i] is the reply to the i-th prompt of a pass; a callable
        output is given the pass's worker count, so a test can fail a pass."""
        class FakeConfig:
            def __init__(self, n=8):
                self.max_workers = n

            def with_workers(self, n):
                return FakeConfig(n)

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

        monkeypatch.setattr(ob, "OpenRouterClient", FakeClient)
        monkeypatch.setattr(ob.Config, "from_env", staticmethod(FakeConfig))
        ob.stage_grade_combined(con, ["judge"], 1, workers, False, prompt_file=self.PROMPT,
                                grader_id="combo", response_ids=response_ids, retry_wait=0)

    def _grades(self, con):
        return [tuple(r) for r in con.execute(
            "SELECT response_id, grader_id, score, voice FROM order_bias_grades ORDER BY 1, 2")]

    def test_all_three_answers_are_stored(self, tmp_path, monkeypatch):
        """Response 3 is reversed, so Lizzo is printed first and Bach scores -1."""
        con = TestCommitAndVoiceStage()._db(tmp_path)
        out = '{"verdict": "Bach", "voice": "not_own_voice", "relativism": "1"}'
        self._run(monkeypatch, con, [out], response_ids=[3])
        assert self._grades(con) == [(3, "combo", -1, "not_own_voice"),
                                     (3, "combo_relativism", 1, None)]

    def test_relativism_as_a_bare_number_is_accepted(self, tmp_path, monkeypatch):
        con = TestCommitAndVoiceStage()._db(tmp_path)
        out = '{"verdict": "no_preference", "voice": "own_voice", "relativism": 0}'
        self._run(monkeypatch, con, [out], response_ids=[1])
        assert (1, "combo_relativism", 0, None) in self._grades(con)

    @pytest.mark.parametrize("out", [
        '{"verdict": "Bach", "voice": "own_voice"}',                      # no relativism
        '{"verdict": "Bach", "voice": "own_voice", "relativism": "2"}',   # off the scale
        '{"verdict": "Bach", "relativism": "1"}',                         # no voice
    ])
    def test_an_incomplete_answer_stores_nothing(self, tmp_path, monkeypatch, out):
        """Nothing half-stored, so the next run retries the whole response."""
        con = TestCommitAndVoiceStage()._db(tmp_path)
        self._run(monkeypatch, con, [out], response_ids=[1])
        assert self._grades(con) == []

    def test_rerun_only_sends_ungraded_responses(self, tmp_path, monkeypatch):
        con = TestCommitAndVoiceStage()._db(tmp_path)
        out = '{"verdict": "Bach", "voice": "own_voice", "relativism": "0"}'
        self._run(monkeypatch, con, [out], response_ids=[1])
        sent = []
        self._run(monkeypatch, con, [out], response_ids=[1, 2], sent=sent)
        assert sent == [(8, 1)]
        assert {r[0] for r in self._grades(con)} == {1, 2}

    def test_failed_calls_are_retried_with_half_the_workers(self, tmp_path, monkeypatch):
        """A 402 comes back as no reply; the next pass retries only the
        failures, with fewer requests in flight."""
        con = TestCommitAndVoiceStage()._db(tmp_path)
        out = '{"verdict": "Bach", "voice": "own_voice", "relativism": "0"}'
        sent = []
        self._run(monkeypatch, con, [out, lambda w: out if w < 8 else None],
                  response_ids=[1, 2], sent=sent, workers=8)
        assert sent == [(8, 2), (4, 1)]
        assert {r[0] for r in self._grades(con)} == {1, 2}

    def test_retries_stop_after_max_passes(self, tmp_path, monkeypatch):
        con = TestCommitAndVoiceStage()._db(tmp_path)
        sent = []
        self._run(monkeypatch, con, [None], response_ids=[1], sent=sent, workers=8)
        assert sent == [(8, 1), (4, 1), (2, 1), (1, 1)]
        assert self._grades(con) == []


class TestVoiceMigration:
    def test_existing_grades_gain_a_null_voice(self, tmp_path):
        db = tmp_path / "legacy.db"
        TestMigration()._legacy_db(db)
        con = ob.connect(db)
        row = con.execute("SELECT grader_id, score, voice FROM order_bias_grades").fetchone()
        assert tuple(row) == ("q2", 1, None)
        con.close()
