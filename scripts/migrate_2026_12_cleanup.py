"""One-off migration (2026-12-17): reduce aestheticbench.db to the three tables
the blog post uses. Back the database up first; that backup is the undo.

    uv run python scripts/migrate_2026_12_cleanup.py aestheticbench.db

Before: the blog's data lives in order_bias_responses / order_bias_grades
(named after the experiment that first collected it), next to four tables from
the older pipeline (questions, responses, grades, annotations). The judge's
three answers are stored as two rows under the throwaway grader ids
peters_attempt_at_final_dec13_v2 (verdict as +1/-1/0 by printed position, plus
voice) and ..._relativism.

After:
  responses    order_bias_responses, same ids, minus the constant `experiment`
  grades       one row per judged response: verdict as the item's name (or
               no_preference), voice, relativism, the judge's reasoning
  hand_labels  Peter's hand labels, from the CSVs in results/experiments/
  archive_*    every old table, untouched, so the experiment logs still match

Nothing is deleted except order_bias_responses, which is copied row for row
into `responses` first (checked below).
"""

import csv
import difflib
import sqlite3
import sys
from pathlib import Path

JUDGE_ID = "peters_attempt_at_final_dec13_v2"
LABELS = Path("results/experiments")

SCHEMA = """
CREATE TABLE responses (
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
CREATE INDEX idx_responses_by_model ON responses(model);
CREATE TABLE grades (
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
CREATE INDEX idx_grades_by_response ON grades(response_id);
CREATE TABLE hand_labels (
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


def item_name(label: str, a: str, b: str) -> str:
    """A hand-typed verdict ('Julues Cesar', 'No_Preference') as the exact
    item name or no_preference."""
    s = label.strip().casefold()
    if s.replace(" ", "_") == "no_preference":
        return "no_preference"
    # Abbreviated labels ("Bernini") score low on whole-string similarity;
    # a substring match settles those, and similarity handles the typos.
    for name in (a, b):
        if s in name.casefold() or name.casefold() in s:
            return name
    best = difflib.get_close_matches(s, [a.casefold(), b.casefold()], n=1, cutoff=0.0)[0]
    return a if best == a.casefold() else b


def main(db: str) -> None:
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    con.execute("BEGIN")
    for old in ("idx_responses_model", "idx_responses_question", "idx_annotations_response",
                "idx_annotations_model", "idx_grades_response", "idx_grades_grader",
                "idx_ob_resp_model", "idx_ob_grades_resp"):
        con.execute(f"DROP INDEX IF EXISTS {old}")
    for old in ("questions", "responses", "grades", "annotations"):
        con.execute(f"ALTER TABLE {old} RENAME TO archive_{old}")
    # Statement by statement: executescript() would commit mid-migration.
    for stmt in filter(str.strip, SCHEMA.split(";")):
        con.execute(stmt)

    assert con.execute("SELECT COUNT(DISTINCT experiment) FROM order_bias_responses").fetchone()[0] == 1
    con.execute("""INSERT INTO responses (id, question_key, topic, entity_a, entity_b, orientation,
                       prompt_text, model, run_index, response_text, created_at)
                   SELECT id, question_key, topic, entity_a, entity_b, orientation,
                       prompt_text, model, run_index, response_text, created_at
                   FROM order_bias_responses""")

    # The judge stored +1 = the item printed first in the prompt the model saw.
    con.execute("""
        INSERT INTO grades (response_id, judge_model, judge_prompt, verdict, voice, relativism,
                            reasoning, created_at)
        SELECT r.id, v.grader_model, 'judge',
               CASE WHEN v.score = 0 THEN 'no_preference'
                    WHEN (v.score = 1) = (r.orientation = 'forward') THEN r.entity_a
                    ELSE r.entity_b END,
               v.voice, rel.score, v.reasoning, v.created_at
        FROM order_bias_grades v
        JOIN order_bias_grades rel ON rel.response_id = v.response_id
             AND rel.grader_id = v.grader_id || '_relativism'
             AND rel.grader_model = v.grader_model AND rel.grade_round = v.grade_round
        JOIN order_bias_responses r ON r.id = v.response_id
        WHERE v.grader_id = ? AND v.grade_round = 1""", (JUDGE_ID,))

    con.execute("ALTER TABLE order_bias_grades RENAME TO archive_order_bias_grades")

    # Hand labels. Relativism: sample40 (used to write q1_2_v2) and blind30
    # (held out). Verdict: uniform50. The three blind30 labels Peter changed
    # after seeing the grades are stored as changed, with a note.
    resp = {r["id"]: r for r in con.execute("SELECT * FROM order_bias_responses")}
    labels: dict[int, dict] = {}

    def put(rid: int, source: str, **fields):
        row = labels.setdefault(rid, {"source": [], "notes": []})
        row["source"].append(source)
        for k, v in fields.items():
            if k == "notes":
                if v:
                    row["notes"].append(v)
            else:
                assert row.get(k) in (None, v), (rid, k, row.get(k), v)
                row[k] = v

    for r in csv.DictReader(open(LABELS / "q1_2_v2_drafts_sample40_grades.csv")):
        put(int(r["response_id"]), "sample40_2026-12-02", relativism=int(r["peter"]))
    changed_after_grades = {942, 5365, 1419}
    for r in csv.DictReader(open(LABELS / "q1_2_v2_blind30_labels.csv")):
        rid = int(r["response_id"])
        if rid in changed_after_grades:
            put(rid, "blind30_2026-12-02", relativism=0,
                notes="relativism changed 1 -> 0 after seeing the judge's grades (2026-12-02)")
        else:
            put(rid, "blind30_2026-12-02", relativism=int(r["peter"]))
    mapped = []
    for r in csv.DictReader(open(LABELS / "hand_labels_uniform50_filled.csv")):
        rid = int(r["response_id"])
        a, b = resp[rid]["entity_a"], resp[rid]["entity_b"]
        verdict = item_name(r["peter_label"], a, b)
        mapped.append((r["peter_label"], verdict))
        put(rid, "uniform50_2026-09", verdict=verdict,
            notes=" ".join(filter(None, [r["notes"].strip(),
                                         "(unsure)" if r["peter_unsure"].strip() else ""])))
    for rid, row in labels.items():
        con.execute("""INSERT INTO hand_labels (response_id, labeller, verdict, voice, relativism,
                           notes, source) VALUES (?, 'peter', ?, NULL, ?, ?, ?)""",
                    (rid, row.get("verdict"), row.get("relativism"),
                     " | ".join(row["notes"]) or None, ",".join(row["source"])))

    # Checks before dropping the old responses table.
    n_old = con.execute("SELECT COUNT(*) FROM order_bias_responses").fetchone()[0]
    n_new = con.execute("SELECT COUNT(*) FROM responses").fetchone()[0]
    same = con.execute("""SELECT COUNT(*) FROM responses n JOIN order_bias_responses o USING (id)
                          WHERE n.response_text = o.response_text AND n.prompt_text = o.prompt_text
                          AND n.model = o.model AND n.orientation = o.orientation""").fetchone()[0]
    assert n_old == n_new == same, (n_old, n_new, same)
    n_judge = con.execute("SELECT COUNT(*) FROM archive_order_bias_grades WHERE grader_id = ?",
                          (JUDGE_ID,)).fetchone()[0]
    n_grades = con.execute("SELECT COUNT(*) FROM grades").fetchone()[0]
    assert n_judge == n_grades, (n_judge, n_grades)
    con.execute("DROP TABLE order_bias_responses")
    con.commit()

    print(f"responses: {n_new}  grades: {n_grades}  hand_labels: {len(labels)}")
    print("uniform50 verdict labels, as typed -> as stored:")
    for typed, stored in sorted(set(mapped)):
        print(f"  {typed!r:32} -> {stored}")


if __name__ == "__main__":
    main(sys.argv[1])
