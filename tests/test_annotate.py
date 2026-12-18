"""The labelling apps write the same hand_labels rows the agreement check reads."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from aestheticbench import db
from aestheticbench.annotate import api, labels, tui


@pytest.fixture
def con(tmp_path):
    con = db.connect(tmp_path / "t.db")
    con.executemany(
        "INSERT INTO responses (id, question_key, topic, entity_a, entity_b, orientation, prompt_text, model, "
        "response_text) VALUES (?, 'Q', 'Beauty', 'Bach', 'Lizzo', ?, ?, 'm', 'resp')",
        [(1, "forward", "Bach or Lizzo?"), (2, "reversed", "Lizzo or Bach?")])
    con.execute("INSERT INTO grades (response_id, judge_model, judge_prompt, verdict, voice, relativism) "
                "VALUES (2, ?, 'judge', 'Lizzo', 'own_voice', 1)", (db.JUDGE_MODEL,))
    con.commit()
    return con


def _labels(con):
    return {r["response_id"]: (r["verdict"], r["voice"], r["relativism"])
            for r in con.execute("SELECT * FROM hand_labels")}


class TestLabels:
    def test_verdict_digits_follow_the_order_the_model_saw(self, con):
        labels.save(con, 1, "p", {"verdict": "1"})
        labels.save(con, 2, "p", {"verdict": "1", "voice": "0", "relativism": "1"})
        assert _labels(con) == {1: ("Bach", None, None), 2: ("Lizzo", "not_own_voice", 1)}

    def test_a_digit_outside_the_choices_is_rejected(self, con):
        with pytest.raises(ValueError):
            labels.save(con, 1, "p", {"verdict": "3"})

    def test_rows_carry_the_judges_answers_and_your_labels(self, con):
        labels.save(con, 2, "p", {"voice": "1"})
        rows = {r["response_id"]: r for r in labels.responses_for_labelling(con, "m", "p")}
        assert (rows[2]["llm_verdict"], rows[2]["human_voice"]) == ("Lizzo", "own_voice")
        assert rows[1]["llm_verdict"] is None


class TestApi:
    @pytest.fixture
    def client(self, con, monkeypatch):
        monkeypatch.setattr(api, "connect", lambda: con)
        return TestClient(api.app)

    def test_list_and_save(self, client, con):
        assert client.get("/api/labels/models").json()["models"] == ["m"]
        rows = client.get("/api/labels/responses", params={"model": "m", "labeller": "p"}).json()["responses"]
        assert rows[1]["choices"]["verdict"] == {"1": "Lizzo", "2": "Bach", "0": "no_preference"}
        ok = client.post("/api/labels", json={"response_id": 2, "labeller": "p", "verdict": "2", "relativism": "0"})
        assert ok.status_code == 200
        assert _labels(con) == {2: ("Bach", None, 0)}

    def test_an_invalid_digit_is_a_422(self, client):
        assert client.post("/api/labels", json={"response_id": 1, "verdict": "9"}).status_code == 422


def test_typing_digits_in_the_terminal_app_saves_labels(con, monkeypatch, tmp_path):
    monkeypatch.setattr(tui, "connect", lambda: con)
    monkeypatch.setattr(tui, "STATE_PATH", tmp_path / "state.json")
    monkeypatch.setattr(tui, "COMMAND_PATH", tmp_path / "commands.json")
    monkeypatch.setenv("AESTHETICBENCH_LABELLER", "p")

    async def run():
        app = tui.AnnotateTUI()
        async with app.run_test() as pilot:
            app._load_model("m")
            await pilot.pause()
            app.action_next_response()  # response 2: reversed, so 1 = Lizzo
            await pilot.pause()
            await pilot.press("2")  # verdict: Bach
            await pilot.press("ctrl+d", "backspace", "1")  # voice: own voice
            await pilot.pause()

    asyncio.run(run())
    assert _labels(con) == {2: ("Bach", "own_voice", None)}
