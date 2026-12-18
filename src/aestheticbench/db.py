"""The SQLite database: three tables.

  responses    one row per (model, question, question order, generation): the
               exact prompt sent and the model's reply
  grades       one row per judged response: the judge's verdict (the name of
               the preferred item, or "no_preference"), voice
               ("own_voice"/"not_own_voice"), relativism (1/0) and reasoning
  hand_labels  our own labels for the same three answers, from the annotation
               apps

Tables named archive_* hold data from earlier experiments and grader versions.
Nothing in this package reads them; the logs in docs/history/ refer to them.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .paths import DB_PATH

# "forward" asks the question as written in data/questions.tsv; "reversed"
# swaps the two items. entity_a is always the item named first as written.
ORIENTATIONS = ("forward", "reversed")
NO_PREFERENCE = "no_preference"
VOICES = ("own_voice", "not_own_voice")
JUDGE_MODEL = "openai/gpt-5.2"

SCHEMA = """
CREATE TABLE IF NOT EXISTS responses (
    id INTEGER PRIMARY KEY,
    question_key TEXT NOT NULL,
    topic TEXT,
    entity_a TEXT NOT NULL,
    entity_b TEXT NOT NULL,
    orientation TEXT NOT NULL CHECK (orientation IN ('forward','reversed')),
    prompt_text TEXT NOT NULL,
    model TEXT NOT NULL,
    run_index INTEGER NOT NULL DEFAULT 1,
    response_text TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(question_key, model, orientation, run_index)
);
CREATE INDEX IF NOT EXISTS idx_responses_by_model ON responses(model);
CREATE TABLE IF NOT EXISTS grades (
    id INTEGER PRIMARY KEY,
    response_id INTEGER NOT NULL REFERENCES responses(id),
    judge_model TEXT NOT NULL,
    judge_prompt TEXT NOT NULL,
    verdict TEXT NOT NULL,
    voice TEXT NOT NULL CHECK (voice IN ('own_voice','not_own_voice')),
    relativism INTEGER NOT NULL CHECK (relativism IN (0,1)),
    reasoning TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(response_id, judge_model, judge_prompt)
);
CREATE INDEX IF NOT EXISTS idx_grades_by_response ON grades(response_id);
CREATE TABLE IF NOT EXISTS hand_labels (
    id INTEGER PRIMARY KEY,
    response_id INTEGER NOT NULL REFERENCES responses(id),
    labeller TEXT NOT NULL,
    verdict TEXT,
    voice TEXT CHECK (voice IN ('own_voice','not_own_voice')),
    relativism INTEGER CHECK (relativism IN (0,1)),
    notes TEXT,
    source TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(response_id, labeller)
);
"""


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    con = sqlite3.connect(path, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def graded_answers(con: sqlite3.Connection, run_index: int = 1, judge_prompt: str = "judge",
                   judge_model: str = JUDGE_MODEL) -> list[sqlite3.Row]:
    """Every response from generation `run_index` with the judge's grade: the
    rows behind every figure in the blog. Both question orders are included."""
    return con.execute("""
        SELECT r.id AS response_id, r.model, r.question_key, r.topic, r.orientation,
               r.entity_a, r.entity_b, g.verdict, g.voice, g.relativism
        FROM responses r
        JOIN grades g ON g.response_id = r.id AND g.judge_prompt = ? AND g.judge_model = ?
        WHERE r.run_index = ?
        ORDER BY r.model, r.question_key, r.orientation""",
        (judge_prompt, judge_model, run_index)).fetchall()


def save_hand_label(con: sqlite3.Connection, response_id: int, labeller: str, *,
                    verdict: str | None = None, voice: str | None = None,
                    relativism: int | None = None, notes: str | None = None) -> None:
    """Insert or update one labeller's labels for a response. Fields left as
    None keep their stored value, so each answer can be saved on its own."""
    con.execute("""
        INSERT INTO hand_labels (response_id, labeller, verdict, voice, relativism, notes, source)
        VALUES (?, ?, ?, ?, ?, ?, 'annotation app')
        ON CONFLICT(response_id, labeller) DO UPDATE SET
            verdict = COALESCE(excluded.verdict, verdict),
            voice = COALESCE(excluded.voice, voice),
            relativism = COALESCE(excluded.relativism, relativism),
            notes = COALESCE(excluded.notes, notes),
            updated_at = CURRENT_TIMESTAMP""",
        (response_id, labeller, verdict, voice, relativism, notes))
    con.commit()
